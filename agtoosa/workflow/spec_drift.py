"""Spec-to-code drift gate: code needs an approved owner spec, approved criteria need proof (DEV-279).

The decision logic takes plain data (spec texts, test texts, changed paths), so it never reads the
graph. ``collect_inputs`` is the only function that touches the disk and git. A change is blocked when

* it touches a code unit that no approved spec owns (owner = a path or directory listed in a task,
  work package or evidence line of the spec, or a spec-linked path passed in from graph edges), or
* an approved criterion of an affected spec lost its proof (a test that cited ``DEV-n`` and ``AC-n``
  at the base ref no longer does, or its test failed in the supplied JUnit results), or an approved
  spec that the change edits has a criterion with no proof at all.

A spec that the change itself moved into the archive still owns its code (DEV-308); a spec that was
already archived at the base ref owns nothing, so an old story never approves a new change.

Overrides reuse the logged human approvals of ``agtoosa override`` under the rule ``AGT-SPEC_DRIFT``.
"""

from __future__ import annotations

import fnmatch
from agtoosa.core import criteria as criterion_reader
import json
import os
import re
import subprocess
import tomllib
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from agtoosa.core.findings import Finding
from agtoosa.workflow import overrides as ov
from agtoosa.workflow import proof_regions
from agtoosa.workflow import work_packages as wp
from agtoosa.workflow.change_base import find_change_base

RULE_ID = "AGT-SPEC_DRIFT"
CONFIG_PATH = Path("docs") / "spec-drift.json"
SPEC_GLOB = "docs/specs/spec-DEV-*.md"
ARCHIVE_DIR = "docs/archive/specs"
CODE_SUFFIXES = (".py", ".js", ".ts", ".tsx", ".sh", ".css", ".html", ".rs", ".swift")
BUILD_DIRS = ("target", ".build")  # Rust and Swift build output (DEV-342)
SKIP_WALK = set(BUILD_DIRS) | {".git", ".venv", "node_modules", ".agtoosa", "__pycache__"}
SKIP_AT_ROOT = {"build", "dist", "vendor"}  # the same folders the allowlist below names
MAX_UNMATCHED = 10
# Generated, vendored, test and documentation paths never need an owner spec.
DEFAULT_ALLOWLIST = (
    "build/*", "dist/*", "node_modules/*", "vendor/*", "*.egg-info/*", ".venv/*", ".git/*", ".github/*",
    "tests/*", "docs/*", "*/__pycache__/*", "*_pb2.py", "*.min.js", "*.generated.*",
)
APPROVED_WORDS = ("build-ready", "in progress", "done", "delivered", "shipped", "completed", "complete",
                  "implemented", "verified", "closed")
UNAPPROVED_WORDS = ("planned", "draft", "backlog", "proposed", "amended", "needs re-approval")
STORY_ID = re.compile(r"\bDEV-\d+[a-z]?\b")
CRITERION_ID = criterion_reader.REFERENCE
HEADING = re.compile(r"^# (DEV-\d+[a-z]?): (.+)$", re.MULTILINE)
STATUS = re.compile(r"\*\*Status:\*\*\s*(.+)")
CRITERION_LINE = re.compile(r"^- (?:\[[ xX]\] )?\*{0,2}(AC-\d+)\*{0,2}[:\s]\s*(.+)$", re.MULTILINE)
BACKTICK = re.compile(r"`([^`\n]+)`")
PATH_LIKE = re.compile(r"^[\w.*\-]+(?:/[\w.*\-]*)+$|^[\w\-]+\.(?:py|js|ts|tsx|sh|css|html|md|yml|yaml|json|rs|swift)$")
OWNER_SECTIONS = ("task", "evidence", "work package", "files")
MAX_TEXT = 1_000_000


class DriftConfigError(ValueError):
    """The allowlist file exists but cannot be read."""


def spec_status_approved(status: str) -> bool:
    low = status.lower()
    if any(word in low for word in UNAPPROVED_WORDS):
        return False
    return any(word in low for word in APPROVED_WORDS)


def parse_spec(rel_path: str, text: str) -> Dict[str, Any]:
    """One spec as data. A spec with no ``# DEV-n: title`` heading or no criteria is malformed."""
    heading = HEADING.search(text)
    spec: Dict[str, Any] = {"path": rel_path, "story": "", "title": "", "status": "", "approved": False,
                            "criteria": [], "owners": [], "malformed": ""}
    if not heading:
        spec["malformed"] = "missing '# DEV-n: title' heading"
        return spec
    spec["story"], spec["title"] = heading.group(1), heading.group(2).strip()
    status = STATUS.search(text)
    spec["status"] = status.group(1).strip() if status else ""
    spec["approved"] = spec_status_approved(spec["status"])
    rows, issues = criterion_reader.parse(text)
    spec["criteria"] = [row[0] for row in rows]
    if issues:
        spec["malformed"] = "; ".join(issues)
    if not spec["criteria"]:
        spec["malformed"] = "no acceptance criteria (AC-n) found"
    spec["owners"] = owner_patterns(text)
    return spec


def owner_patterns(text: str) -> List[str]:
    """Paths and directories a spec names in its task, work package and evidence lines."""
    found: List[str] = []
    section = ""
    for line in text.splitlines():
        if line.startswith("#"):
            section = line.lstrip("# ").lower()
            continue
        if not any(word in section for word in OWNER_SECTIONS) or CRITERION_LINE.match(line):
            continue
        for token in BACKTICK.findall(line):
            token = token.strip().rstrip(",.;:")
            if " " in token or token.startswith(("http", "/", "-", "~")) or ".." in token:
                continue
            if PATH_LIKE.match(token) and token not in found:
                found.append(token)
    return found


def load_allowlist(root: Path) -> List[str]:
    """Built-in generated and vendor patterns plus ``docs/spec-drift.json`` ``{"allowlist": [...]}``."""
    extra: List[str] = []
    path = root / CONFIG_PATH
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            extra = [str(p) for p in data.get("allowlist", [])]
            if not isinstance(data.get("allowlist", []), list):
                raise TypeError("allowlist must be a list")
        except (ValueError, TypeError, AttributeError, OSError) as exc:
            raise DriftConfigError(f"{CONFIG_PATH.as_posix()} is unreadable: {exc}") from exc
    return list(DEFAULT_ALLOWLIST) + extra


def is_allowlisted(path: str, allowlist: Iterable[str]) -> bool:
    return any(fnmatch.fnmatch(path, pat) or wp.owns(pat, path) for pat in allowlist)


def is_native_test_or_build(path: str) -> bool:
    """Rust tests under any ``tests/``, Swift tests under ``Tests/`` or ``*Tests/``, and build output (DEV-342)."""
    return any(p in BUILD_DIRS for p in path.split("/")[:-1]) or proof_regions.in_test_folder(path)


def is_code_unit(path: str, allowlist: Iterable[str]) -> bool:
    if path.endswith(proof_regions.PROOF_SUFFIXES) and is_native_test_or_build(path):
        return False
    return path.endswith(CODE_SUFFIXES) and not is_allowlisted(path, allowlist)


def proof_pairs(test_texts: Dict[str, str]) -> Dict[Tuple[str, str], Set[str]]:
    """(story, criterion) -> test files that cite both. A line citing both always counts; a file
    citing exactly one story proves that story's criteria wherever they appear in the file."""
    pairs: Dict[Tuple[str, str], Set[str]] = {}
    for path, text in test_texts.items():
        if not CRITERION_ID.search(text):
            continue
        text = proof_regions.test_code(path, text)  # Rust and Swift: test code only (DEV-342)
        stories = set(STORY_ID.findall(text))
        for line in text.splitlines():
            line_stories, line_criteria = STORY_ID.findall(line), CRITERION_ID.findall(line)
            for story in line_stories:
                for crit in line_criteria:
                    pairs.setdefault((story, crit), set()).add(path)
        if len(stories) == 1:
            story = next(iter(stories))
            for crit in set(CRITERION_ID.findall(text)):
                pairs.setdefault((story, crit), set()).add(path)
    return pairs


def failing_test_files(junit_xml: str, test_texts: Optional[Dict[str, str]] = None,
                       unmatched: Optional[List[str]] = None, root: Optional[Path] = None) -> Set[str]:
    """Test files with a failed or errored case in a JUnit report. With ``test_texts``, Rust and Swift
    cases (cargo nextest, swift test) are matched by crate or module, type and test name; cases that match
    no file go to ``unmatched``. ``root`` finds crate names and test files that ``test_texts`` leaves out."""
    failed: Set[str] = set()
    try:
        report = ElementTree.fromstring(junit_xml)
    except ElementTree.ParseError as exc:
        raise DriftConfigError(f"JUnit results are not valid XML: {exc}") from exc
    texts = test_texts or {}
    native: Optional[Dict[str, List[proof_regions.Case]]] = None
    crates: Dict[str, Tuple[str, str]] = {}
    for case in report.iter("testcase"):
        if case.find("failure") is None and case.find("error") is None:
            continue
        if case.get("file"):
            failed.add(case.get("file", "").replace("\\", "/"))
            continue
        dotted, name = case.get("classname", ""), case.get("name", "")  # module path, or module.Class for a test class
        guesses = {dotted.replace(".", "/") + ".py", dotted.rsplit(".", 1)[0].replace(".", "/") + ".py"}
        failed |= guesses
        if test_texts is None or guesses & set(texts) or (root and any((root / g).is_file() for g in guesses)):
            continue
        if native is None:  # read once, and only for a report that is not all Python
            native = {p: proof_regions.read_tests(p, t).cases for p, t in texts.items() if proof_regions.is_proof_source(p)}
            crates = crate_names(root, native) if root else {}
        hits = proof_regions.files_of_failed_test(dotted, name, native, crates)
        failed |= hits
        if not hits and unmatched is not None:
            unmatched.append(f"{dotted}::{name}".strip(":"))
    return failed


def crate_names(root: Path, paths: Iterable[str]) -> Dict[str, Tuple[str, str]]:
    """Rust file -> (name of its crate, path inside the crate), from the nearest ``Cargo.toml`` with a package."""
    names: Dict[Path, str] = {}

    def name_in(folder: Path) -> str:
        if folder not in names:
            try:
                package = tomllib.loads(_read_text(folder / "Cargo.toml")).get("package", {})
                names[folder] = str(package.get("name", "")) if isinstance(package, dict) else ""
            except tomllib.TOMLDecodeError:
                names[folder] = ""
        return names[folder]

    found: Dict[str, Tuple[str, str]] = {}
    for path in paths:
        for folder in Path(path).parents if path.endswith(".rs") else ():
            if name_in(root / folder):
                found[path] = (names[root / folder], Path(path).relative_to(folder).as_posix())
                break
    return found


def _owning(spec: Dict[str, Any], path: str, extra: Dict[str, Set[str]]) -> bool:
    if any(wp.owns(pat, path) for pat in spec["owners"]):
        return True
    return path in extra.get(spec["story"], set())


def evaluate(
    changed: List[str],
    specs: List[Dict[str, Any]],
    proof_now: Dict[Tuple[str, str], Set[str]],
    proof_before: Dict[Tuple[str, str], Set[str]],
    allowlist: List[str],
    failing: Optional[Set[str]] = None,
    linked: Optional[Dict[str, Set[str]]] = None,
    active_overrides: Optional[List[Dict[str, Any]]] = None,
    retargeted: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Decide the drift verdict from data. ``linked`` is story -> paths from graph edges."""
    failing, linked = failing or set(), linked or {}
    result: Dict[str, Any] = {"changed": len(changed), "unspecified": [], "unapproved_owner": [], "affected": [],
                              "lost_proof": [], "unproven": [], "failing_proof": [], "malformed": [], "overridden": [],
                              "skipped_malformed": []}
    changed_set = set(changed)
    good = [s for s in specs if not s["malformed"]]
    for spec in specs:
        if spec["malformed"]:
            (result["malformed"] if spec["path"] in changed_set else result["skipped_malformed"]).append(
                {"path": spec["path"], "problem": spec["malformed"]})

    for path in sorted(changed):
        if not is_code_unit(path, allowlist):
            continue
        owners = [s for s in good if _owning(s, path, linked)]
        if any(s["approved"] for s in owners):
            continue
        (result["unapproved_owner"] if owners else result["unspecified"]).append(
            {"path": path, "specs": [s["story"] for s in owners]} if owners else path)

    for spec in good:
        if not spec["approved"]:
            continue
        touches = sorted(p for p in changed_set if _owning(spec, p, linked) and is_code_unit(p, allowlist))
        edited = spec["path"] in changed_set and spec["path"] not in (retargeted or ())
        proving = {c: proof_now.get((spec["story"], c), set()) for c in spec["criteria"]}
        proving_files = set().union(*proving.values()) if proving else set()
        tests_changed = sorted(proving_files & changed_set)
        if not (touches or edited or tests_changed):
            continue
        crits = []
        for crit in spec["criteria"]:
            files = proving[crit]
            entry = {"id": crit, "proof": sorted(files), "state": "proven"}
            if (spec["story"], crit) in proof_before and not files:
                entry["state"] = "lost"
                result["lost_proof"].append({"story": spec["story"], "criterion": crit, "path": spec["path"]})
            elif files and files <= failing:
                entry["state"] = "failing"
                result["failing_proof"].append({"story": spec["story"], "criterion": crit, "path": spec["path"],
                                                "tests": sorted(files)})
            elif not files and edited:
                entry["state"] = "unproven"
                result["unproven"].append({"story": spec["story"], "criterion": crit, "path": spec["path"]})
            crits.append(entry)
        result["affected"].append({"story": spec["story"], "title": spec["title"], "path": spec["path"],
                                   "changed_code": touches, "criteria": crits})

    findings = to_findings(result)
    covered: List[Dict[str, Any]] = []
    for f in findings:
        hit = next((o for o in (active_overrides or []) if o["rule"] == RULE_ID and
                    (o["scope"] == "*" or wp.owns(o["scope"], f.path))), None)
        if hit:
            covered.append({"finding": f.to_dict(), "override": hit["id"], "approved_by": hit["approved_by"],
                            "expires": hit["expires"]})
    covered_prints = {c["finding"]["fingerprint"] for c in covered}
    result["overridden"] = covered
    result["findings"] = [f for f in findings if f.fingerprint() not in covered_prints]
    result["blocked"] = bool(result["findings"])
    return result


def to_findings(result: Dict[str, Any]) -> List[Finding]:
    out: List[Finding] = []
    for path in result["unspecified"]:
        out.append(Finding(RULE_ID, "error", f"Code change has no owning spec: '{path}' is not listed in any approved "
                           "spec task. Run 'agtoosa spec drift' for an amendment proposal.", path))
    for item in result["unapproved_owner"]:
        out.append(Finding(RULE_ID, "error", f"'{item['path']}' is owned only by a spec that is not approved yet "
                           f"({', '.join(item['specs'])}). Approve the spec first.", item["path"]))
    for item in result["lost_proof"]:
        out.append(Finding(RULE_ID, "error", f"{item['story']} {item['criterion']} lost its proof: a test cited it at the "
                           "base ref and none does now.", item["path"]))
    for item in result["failing_proof"]:
        out.append(Finding(RULE_ID, "error", f"{item['story']} {item['criterion']} has no passing proof: "
                           f"{', '.join(item['tests'])} failed.", item["path"]))
    for item in result["unproven"]:
        out.append(Finding(RULE_ID, "error", f"{item['story']} {item['criterion']} has no test that cites it, and the "
                           "spec was edited in this change.", item["path"]))
    for item in result["malformed"]:
        out.append(Finding(RULE_ID, "error", f"Spec is malformed: {item['problem']}.", item["path"]))
    return out


def summary_lines(result: Dict[str, Any]) -> List[str]:
    """Short drift summary shared by the CLI, the CI gate and the PR bot comment."""
    lines = [f"Spec drift: {'BLOCKED' if result['blocked'] else 'clean'}; {result['changed']} changed file(s), "
             f"{len(result['affected'])} affected spec(s)."]
    for spec in result["affected"]:
        states = ", ".join(f"{c['id']}={c['state']}" for c in spec["criteria"])
        lines.append(f"- {spec['story']} {spec['title']}: {states}")
    for f in result["findings"]:
        lines.append(f"- {f['message'] if isinstance(f, dict) else f.message}")
    unmatched = result.get("unmatched_failures", [])
    for name in unmatched[:MAX_UNMATCHED]:
        lines.append(f"- failed test matches no test file: {name}")
    if len(unmatched) > MAX_UNMATCHED:
        lines.append(f"- and {len(unmatched) - MAX_UNMATCHED} more failed tests that match no test file")
    for c in result["overridden"]:
        lines.append(f"- overridden by {c['approved_by']} until {c['expires']} ({c['override']}): {c['finding']['message']}")
    return lines


# --- amendment proposals (AC-3): text only, never edits a spec -----------------------------------

def propose_amendments(result: Dict[str, Any], specs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """For each unspecified change, the nearest approved spec to amend, or a new spec."""
    proposals: List[Dict[str, Any]] = []
    approved = [s for s in specs if s["approved"] and not s["malformed"]
                and not s["path"].startswith(f"{ARCHIVE_DIR}/")]
    by_target: Dict[str, List[str]] = {}
    for item in result["unspecified"] + [u["path"] for u in result["unapproved_owner"]]:
        best, best_len = "", 0
        for spec in approved:
            for pat in spec["owners"]:
                shared = len(_common_dir(pat, item))
                if shared > best_len:
                    best, best_len = spec["story"], shared
        by_target.setdefault(best, []).append(item)
    for story, paths in sorted(by_target.items()):
        tasks = [f"- [ ] **Task N.1**: Cover `{p}` (new or changed code with no owner)." for p in sorted(paths)]
        if story:
            command = f"agtoosa spec amend {story} --note \"add ownership for {len(paths)} changed file(s)\""
            proposals.append({"action": "amend", "story": story, "paths": sorted(paths), "tasks": tasks, "command": command,
                              "note": "Amending an approved spec sends it back for approval."})
        else:
            command = "agtoosa spec new \"<title>\" " + " ".join(f"--task \"Cover {p}\"" for p in sorted(paths)[:3])
            proposals.append({"action": "new", "story": "", "paths": sorted(paths), "tasks": tasks, "command": command,
                              "note": "No approved spec lives near these files; write a new spec."})
    return proposals


def _common_dir(pattern: str, path: str) -> str:
    a, b = pattern.replace("*", "").split("/")[:-1], path.split("/")[:-1]
    shared: List[str] = []
    for x, y in zip(a, b):
        if x != y:
            break
        shared.append(x)
    return "/".join(shared)


# --- the only part that reads disk and git ---------------------------------------------------------

def _git(root: Path, *argv: str) -> Optional[str]:
    try:
        res = subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=60)
    except (subprocess.SubprocessError, OSError):
        return None
    return res.stdout if res.returncode == 0 else None


def changed_files(root: Path, base_ref: Optional[str]) -> List[str]:
    """Files that are uncommitted, or that this branch changed since it left ``base_ref`` (DEV-317).

    Deleted files and Agtoosa's own folder are left out; a renamed file is listed under its new path."""
    files: Set[str] = set()
    entries = iter((_git(root, "status", "--porcelain", "-z", "-uall") or "").split("\0"))
    for entry in entries:
        if len(entry) > 3:
            files.add(entry[3:])
            if "R" in entry[:2] or "C" in entry[:2]:
                next(entries, None)  # the path it had before
    base = find_change_base(root, base_ref).commit if base_ref else ""
    if base:
        files.update((_git(root, "diff", "-z", "--name-only", "--diff-filter=ACMR", base) or "").split("\0"))
    return sorted(p for p in files if p and not p.startswith(".agtoosa/") and (root / p).is_file())


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")[:MAX_TEXT] if path.stat().st_size <= MAX_TEXT else ""
    except (OSError, UnicodeDecodeError):
        return ""


def archive_base(root: Path, base_ref: Optional[str]) -> Optional[str]:
    """Where "archived on this branch" starts. A review of uncommitted files compares with HEAD, but a fix made
    after the commit that archived the story still belongs to it (DEV-399). Reads local refs only."""
    if base_ref != "HEAD":
        return base_ref
    default = (_git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD") or "").strip()
    for name in filter(None, (default, "origin/main", "origin/master", "main", "master")):
        start = (_git(root, "merge-base", name, "HEAD") or "").strip()
        if start:
            return start
    return base_ref


def newly_archived_specs(root: Path, base_ref: Optional[str]) -> List[Path]:
    """Archived specs whose story was not in the archive at ``base_ref``. None when git cannot say.

    Stories are compared by id, from the file name and the heading, so editing or renaming an older
    archived spec does not make it count again."""
    if not base_ref:
        return []
    listing = _git(root, "ls-tree", "-r", "--name-only", base_ref, "--", ARCHIVE_DIR)
    if listing is None:
        return []
    known = {story for line in listing.splitlines() for story in STORY_ID.findall(line)}
    fresh = []
    for path in sorted(root.glob(f"{ARCHIVE_DIR}/spec-DEV-*.md")):
        heading = HEADING.search(_read_text(path))
        stories = set(STORY_ID.findall(path.name)) | ({heading.group(1)} if heading else set())
        if not stories & known:
            fresh.append(path)
    return fresh


def _skipped_folder(folders: Tuple[str, ...]) -> bool:
    return bool(folders) and (folders[0] in SKIP_AT_ROOT or not SKIP_WALK.isdisjoint(folders))


def native_test_texts(root: Path, citing_only: bool = True) -> Dict[str, str]:
    """Rust and Swift files outside build output, by default only those that cite a criterion (DEV-342)."""
    out: Dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath).relative_to(root).parts
        dirnames[:] = sorted(d for d in dirnames if not _skipped_folder((*here, d)))
        for name in sorted(filenames):
            if name.endswith(proof_regions.PROOF_SUFFIXES):
                text = _read_text(Path(dirpath) / name)
                if not citing_only or CRITERION_ID.search(text):
                    out["/".join((*here, name))] = text
    return out


RETARGET = re.compile(r"^>[ \t]*\*\*Target version:\*\*.*$", re.MULTILINE)


def retargeted_specs(root: Path, base_ref: Optional[str]) -> Set[str]:
    """Specs where only the target version line differs from ``base_ref``. Moving a story to another release
    plans it; it changes nothing that a test could prove."""
    found: Set[str] = set()
    for path in sorted(root.glob(SPEC_GLOB)) if base_ref else []:
        rel = path.relative_to(root).as_posix()
        before, now = _git(root, "show", f"{base_ref}:{rel}"), _read_text(path)
        if before and before != now and RETARGET.sub("", before) == RETARGET.sub("", now):
            found.add(rel)
    return found


def collect_inputs(root: Path, base_ref: Optional[str]) -> Dict[str, Any]:
    """Spec records, current and base-ref test texts, and the allowlist."""
    specs = []
    for path in sorted(root.glob(SPEC_GLOB)) + newly_archived_specs(root, archive_base(root, base_ref)):
        specs.append(parse_spec(path.relative_to(root).as_posix(), _read_text(path)))
    tests_now = {p.relative_to(root).as_posix(): _read_text(p) for p in sorted((root / "tests").rglob("*.py"))} \
        if (root / "tests").is_dir() else {}
    tests_now.update(native_test_texts(root))
    tests_before: Dict[str, str] = {}
    base_ok = False
    if base_ref:
        listing = _git(root, "grep", "-l", "-z", "-E", "[A-Z]+-[0-9]+", base_ref, "--", "tests")
        base_ok = listing is not None or _git(root, "rev-parse", "--verify", base_ref) is not None
        for line in filter(None, (listing or "").split("\0")):
            rel = line.split(":", 1)[-1]
            body = _git(root, "show", f"{base_ref}:{rel}")
            if body:
                tests_before[rel] = body[:MAX_TEXT]
        native = _git(root, "grep", "-l", "-z", "-E", "[A-Z]+-[0-9]+", base_ref, "--", "*.rs", "*.swift")
        for line in filter(None, (native or "").split("\0")):
            rel = line.split(":", 1)[-1]
            if rel in tests_before or _skipped_folder(tuple(rel.split("/")[:-1])):
                continue
            body = _git(root, "show", f"{base_ref}:{rel}")
            if body:
                tests_before[rel] = body[:MAX_TEXT]
    return {"specs": specs, "tests_now": tests_now, "tests_before": tests_before, "base_ok": base_ok,
            "retargeted": retargeted_specs(root, base_ref),
            "allowlist": load_allowlist(root)}


def run(root: Path, base_ref: Optional[str] = None, junit_path: Optional[str] = None,
        linked: Optional[Dict[str, Set[str]]] = None, files: Optional[List[str]] = None) -> Dict[str, Any]:
    """Collect, evaluate and attach the specs. ``files`` overrides the git-derived change list."""
    root = root.resolve()
    if base_ref:
        base_ref = find_change_base(root, base_ref).ref  # first, so a download lands before the base is read
    inputs = collect_inputs(root, base_ref)
    failing: Set[str] = set()
    unmatched: List[str] = []
    if junit_path:
        every_test = {**inputs["tests_now"], **native_test_texts(root, citing_only=False)}
        failing = failing_test_files(_read_text(Path(junit_path)), every_test, unmatched, root)
    try:
        active = ov.active(root)
    except ov.OverrideError:
        active = []
    result = evaluate(files if files is not None else changed_files(root, base_ref), inputs["specs"],
                      proof_pairs(inputs["tests_now"]), proof_pairs(inputs["tests_before"]),
                      inputs["allowlist"], failing, linked, active, inputs["retargeted"])
    result["unmatched_failures"] = unmatched
    result["base_ref"] = base_ref
    result["base_found"] = inputs["base_ok"] if base_ref else None
    result["specs"] = inputs["specs"]
    return result


def public_view(result: Dict[str, Any]) -> Dict[str, Any]:
    """JSON-safe copy without the spec records and Finding objects."""
    view = {k: v for k, v in result.items() if k not in ("specs", "findings")}
    view["findings"] = [f.to_dict() for f in result["findings"]]
    return view
