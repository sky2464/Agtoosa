"""Right-sized testing: tests only when needed or asked (DEV-184).

Decides, from the changed files, whether a change needs tests run, and which tests are the relevant ones.
Docs, config and test-only changes do not need the suite; source changes do; an explicit ask always wins.
The decision names its reason so it can be checked, and unknown file types count as code (the safe side).

With a base ref the whole branch counts, and ``run`` starts the chosen tests and remembers a pass by a
fingerprint of the code. When the project has a graph, it names the single tests the change can reach (DEV-401);
without one, whole test files are chosen by name. The same code is not tested twice on one machine (DEV-399).
"""

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.workflow import change_risk

DOC_SUFFIX = {".md", ".rst", ".txt", ".adoc"}
CONFIG_SUFFIX = {".yml", ".yaml", ".json", ".toml", ".ini", ".cfg", ".lock"}
DOC_DIRS = ("docs/",)
SKIP_PARTS = {".git", ".agtoosa", "__pycache__", "node_modules"}


def classify(rel: str) -> str:
    rel = rel.replace("\\", "/")
    p = Path(rel)
    if rel.startswith(("tests/", "test/")) or re.match(r"^(test_.*|.*_test)\.\w+$", p.name):
        return "test"
    if rel.startswith(DOC_DIRS) or p.suffix.lower() in DOC_SUFFIX or p.name.upper() in ("LICENSE", "CODEOWNERS"):
        return "docs"
    if p.suffix.lower() in CONFIG_SUFFIX or p.name in (".gitignore", ".editorconfig"):
        return "config"
    return "code"


def changed_files(root: Path, since: str = "HEAD") -> Optional[List[str]]:
    try:
        run = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=True).stdout  # noqa: E731
        tracked = run("diff", "-z", "--no-renames", "--name-only", since, "--").split("\0")
        untracked = run("ls-files", "-z", "--others", "--exclude-standard").split("\0")
    except (OSError, subprocess.SubprocessError):
        return None
    return sorted({f for f in tracked + untracked if f and not (set(Path(f).parts) & SKIP_PARTS)})


def related_tests(root: Path, code_files: List[str]) -> List[str]:
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return []
    by_name, by_import = set(), set()
    stems = {Path(f).stem for f in code_files}
    modules = {".".join(Path(f).with_suffix("").parts) for f in code_files}
    for t in sorted(tests_dir.rglob("*.py")):
        text = t.read_text(encoding="utf-8", errors="ignore")
        rel = t.relative_to(root).as_posix()
        if any(t.stem in (f"test_{s}", f"{s}_test") for s in stems):
            by_name.add(rel)
        elif any(re.search(rf"^\s*(from|import)\s+{re.escape(m)}(\s|$|\.)", text, re.MULTILINE) for m in modules):
            by_import.add(rel)
    found = by_name or by_import  # prefer tests named for the module; fall back to tests that import it
    return sorted(found)


def graph_tests(root: Path, files: List[str], since: str) -> "tuple[Optional[Dict[str, str]], str]":
    """Single tests chosen by the project graph, brought up to date first. ``None`` and the reason without an answer."""
    from agtoosa.graph.store import GraphStore
    from agtoosa.parser import ParserEngine
    from agtoosa.workflow import related_tests as rt
    db = root / ".agtoosa" / "graph.db"
    if not db.exists():
        return None, "no project graph; run `agtoosa graph build` for a smaller selection"
    store = GraphStore(db)
    ParserEngine().index_workspace(root, store)
    return rt.choose(root, store, files, since, [f for f in files if classify(f) == "code"])


def _with_risk(result: Dict[str, Any], files: List[str], kinds: Dict[str, List[str]], linked: bool) -> Dict[str, Any]:
    """Classify again from the files as they are now, and never let "no linked test" read as a pass (DEV-411)."""
    changed = kinds["code"] + kinds["config"]
    covered = bool(result["tests"])
    result["coverage"] = "not applicable" if not kinds["code"] else "linked" if covered else "missing"
    if result["coverage"] == "missing":
        result["reason"] += "; no linked test covers this, so it is not a pass"
    result["risk"] = change_risk.assess(files=changed or files, consumers=len(result["tests"]) if linked else None,
                                        graph_current=linked, covered=covered or not kinds["code"]).to_dict()
    return result


def decide(root: Path, files: Optional[List[str]] = None, ask: bool = False, skip: bool = False,
           base_ref: Optional[str] = None) -> Dict[str, Any]:
    from_git = files is None
    since = "HEAD"
    why = "not a git repository and no files given; cannot tell what changed"
    if files is None and base_ref:
        from agtoosa.workflow.change_base import find_change_base
        base = find_change_base(root, base_ref)
        since = base.commit
        files = changed_files(root, base.commit) if base.commit else None
        why = base.reason or why
    elif files is None:
        files = changed_files(root)
    if files is None:
        return {"verdict": "unknown", "reason": why, "files": {}, "tests": [], "run": "run the suite if unsure"}
    kinds: Dict[str, List[str]] = {"code": [], "test": [], "docs": [], "config": []}
    for f in files:
        kinds[classify(f)].append(f)
    if ask:
        verdict, reason = "required", "tests were asked for"
    elif skip:
        verdict, reason = "skipped", "tests were explicitly skipped for this change"
    elif kinds["code"]:
        verdict, reason = "required", f"{len(kinds['code'])} source file(s) changed"
    elif kinds["test"]:
        verdict, reason = "required", "tests changed: run the changed tests only"
    elif files:
        verdict, reason = "not needed", "only docs/config changed"
    else:
        verdict, reason = "not needed", "nothing changed"
    note = ""
    if from_git and files and not ask and not skip:
        chosen, note = graph_tests(root, files, since)
        if chosen is not None:
            reason = f"the graph links {len(chosen)} test(s) to this change" if chosen else "the graph links no test to this change"
            return _with_risk({"verdict": "required" if chosen else "not needed", "reason": reason, "chosen_by": "graph",
                               "why": chosen, "files": {k: v for k, v in kinds.items() if v}, "tests": list(chosen),
                               "run": "pytest " + " ".join(chosen) if chosen else ""}, files, kinds, True)
    tests = kinds["test"] + related_tests(root, kinds["code"]) if verdict == "required" else []
    if from_git:  # a deleted test, a fixture or a helper cannot be run
        tests = [t for t in tests if (root / t).is_file() and re.match(r"^(test_.*|.*_test)\.py$", Path(t).name)]
    run = "pytest " + " ".join(dict.fromkeys(tests)) if tests else ("run the full suite (no related tests found)" if verdict == "required" else "")
    if note:
        reason += f"; chosen by file name because {note}"
    return _with_risk({"verdict": verdict, "reason": reason, "files": {k: v for k, v in kinds.items() if v},
                       "tests": list(dict.fromkeys(tests)), "run": run, "chosen_by": "names", "note": note}, files, kinds, False)


def _python(root: Path) -> str:
    for rel in (".venv/bin/python", ".venv/Scripts/python.exe"):
        if (root / rel).is_file():
            return (root / rel).as_posix()
    if importlib.util.find_spec("pytest"):
        return sys.executable
    return shutil.which("python3") or shutil.which("python") or sys.executable


ENVIRONMENT = ("import json, platform, sys\nfrom importlib import metadata\n"
               "print(json.dumps([sys.version, sys.implementation.name, platform.system(), platform.machine(), "
               "sorted(f\"{d.metadata['Name']}=={d.version}\" for d in metadata.distributions())]))")
POLICY_FILES = (".agtoosa/policy.yml", ".agtoosa/policy.yaml", ".agtoosa/roles.json")
PASS_SCHEMA = 2


def _environment(python: str) -> str:
    """The interpreter that runs the tests, its platform and its installed packages. Empty when it cannot say."""
    try:
        return subprocess.run([python, "-c", ENVIRONMENT], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def fingerprint(root: Path, argv: List[str]) -> str:
    """Identify one verification: command, environment, policy and every file that can change its answer.

    A document counts when a selected test or a conftest names it or its folder, so a changelog edit does not
    repeat unrelated tests. Empty (never reusable) outside Git or when the environment cannot be read."""
    try:
        listing = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root,
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    environment = _environment(argv[0])
    if not environment:
        return ""
    files = sorted(set(filter(None, listing.split("\0"))))
    selected = {a.split("::")[0] for a in argv[1:] if a.split("::")[0].endswith(".py")}
    readers = "".join((root / rel).read_text(encoding="utf-8", errors="ignore") for rel in files
                      if (rel in selected or Path(rel).name == "conftest.py") and (root / rel).is_file())
    digest = hashlib.sha256(json.dumps([PASS_SCHEMA, argv, environment]).encode("utf-8"))

    def add(rel: str) -> None:
        path = root / rel
        if path.is_file():
            digest.update(rel.encode("utf-8", "replace") + b"\0" + hashlib.sha256(path.read_bytes()).digest())

    for rel in files:
        parent = Path(rel).parent.as_posix()
        if classify(rel) != "docs" or Path(rel).name in readers or (parent != "." and parent in readers):
            add(rel)
    for rel in POLICY_FILES:
        add(rel)
    return digest.hexdigest()


def _clean(report: Path) -> bool:
    """True when pytest's report shows at least one test and none skipped. A skipped check proves nothing."""
    try:
        text = report.read_text(encoding="utf-8")
    except OSError:
        return False
    counts = [(re.search(rf'\btests="(\d+)"', suite), re.search(r'\bskipped="(\d+)"', suite))
              for suite in re.findall(r"<testsuite\b[^>]*>", text)]
    return bool(counts) and all(t and k and int(k[1]) == 0 for t, k in counts) and any(int(t[1]) for t, _ in counts)


def _remember(record: Path, passed: str) -> None:
    record.parent.mkdir(parents=True, exist_ok=True)
    partial = record.with_name(record.name + f".{os.getpid()}.tmp")
    partial.write_text(json.dumps({"schema": PASS_SCHEMA, "scope": "local", "passed": passed}) + "\n", encoding="utf-8")
    os.replace(partial, record)


def run_tests(root: Path, tests: List[str], quiet: bool = False) -> Dict[str, Any]:
    """Run these test files unless they already passed on exactly these inputs. Only a complete pass is remembered.

    The record is local evidence: it saves a repeat run on this machine and never stands in for CI or a release gate."""
    argv = [_python(root), "-m", "pytest", "-q", *tests]
    asked = argv
    record = root / ".agtoosa" / "test-scope.json"
    before = fingerprint(root, argv)
    try:
        saved = json.loads(record.read_text(encoding="utf-8"))
        passed = saved.get("passed") if saved.get("schema") == PASS_SCHEMA else None
    except (OSError, ValueError, AttributeError):
        passed = None
    if before and passed == before:
        return {"ran": False, "reused": True, "exit_code": 0}
    record.parent.mkdir(parents=True, exist_ok=True)
    if sum(map(len, tests)) > 20_000:  # Windows limits the length of a command; pytest 8.2 reads arguments from a file
        listing = record.with_name("test-scope.txt")
        listing.write_text("\n".join(tests) + "\n", encoding="utf-8")
        argv = [*argv[:-len(tests)], f"@{listing}"]
    report = record.with_name("test-scope.xml")
    report.unlink(missing_ok=True)
    argv = [*argv[:4], f"--junitxml={report}", *argv[4:]]
    done = subprocess.run(argv, cwd=root, stdout=subprocess.PIPE if quiet else None, text=True, encoding="utf-8", errors="replace")
    code = done.returncode
    if quiet:
        print(done.stdout, file=sys.stderr)
    if code == 0 and before and _clean(report) and fingerprint(root, asked) == before:  # an edit mid-run was not tested
        _remember(record, before)
    return {"ran": True, "exit_code": code}
