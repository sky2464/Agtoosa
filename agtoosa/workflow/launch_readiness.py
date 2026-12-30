"""Project launch checklist behind ``agtoosa ship all --readiness`` (DEV-334).

``ship DEV-n --readiness`` asks whether one story is finished. This asks whether a stranger could
find, trust and use the project. A must-have that is not met blocks; a should-have only warns.
Everything is read from local files and git; nothing is fetched and nothing is changed.
"""

import re
import subprocess
from pathlib import Path
from typing import Callable, Dict, List, NamedTuple, Sequence
from urllib.parse import unquote

from agtoosa.core.security import is_sensitive_filename
from agtoosa.workflow import release_plan as rp
from agtoosa.workflow import verify as vf

MUST, SHOULD = "must", "should"
MAX_READ = 1_000_000
MIN_README = 200
PLACES = ("", ".github", "docs")
FENCE = re.compile(r"(?ms)^\s*(```|~~~).*?^\s*\1")
LINK_TARGET = re.compile(r"\]\(([^)#?\s]+)[^)]*\)")
SAMPLE = (".example", ".sample", ".template", ".dist", ".pub")
TEST_PARTS = {"test", "tests", "fixtures", "testdata"}


class Check(NamedTuple):
    id: str
    need: str
    ok: bool
    message: str
    fix: str = ""


def _read(path: Path) -> str:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            return fh.read(MAX_READ)
    except OSError:
        return ""


def _git_out(root: Path, *argv: str) -> str:
    try:
        res = subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    return res.stdout if res.returncode == 0 else ""


def _present(root: Path, stems: Sequence[str]) -> str:
    """The first file whose name without extension is one of ``stems``, in the places GitHub looks."""
    for place in PLACES:
        folder = root / place
        if folder.is_dir():
            for item in sorted(folder.iterdir()):
                if item.is_file() and item.name.split(".")[0].lower() in stems and _read(item).strip():
                    return item.relative_to(root).as_posix()
    return ""


def _document(cid: str, need: str, stems: Sequence[str], what: str) -> Callable[[Path], Check]:
    def look(root: Path) -> Check:
        found = _present(root, stems)
        return Check(cid, need, bool(found), f"{what}: {found}" if found else f"no {what}",
                     "" if found else f"add {stems[0].upper()}.md")
    return look


def _readme(root: Path) -> Check:
    size = len(_read(root / "README.md").strip())
    if size >= MIN_README:
        return Check("readme", MUST, True, "README.md explains the project")
    return Check("readme", MUST, False, "README.md is missing or almost empty", "say what the project does, how to install it and how to start")


def _readme_links(root: Path) -> Check:
    broken = []
    home = root.resolve()
    for raw in LINK_TARGET.findall(FENCE.sub("", _read(root / "README.md"))):
        target = unquote(raw.strip("<>"))
        if re.match(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)", target):
            continue
        path = (home / target.lstrip("/")).resolve()
        if path.is_relative_to(home) and not path.exists() and target not in broken:
            broken.append(target)
    if broken:
        return Check("readme-links", MUST, False, f"README.md links to missing files: {', '.join(broken[:5])}", "fix or remove the links")
    return Check("readme-links", MUST, True, "every local link in README.md works")


def _versions(root: Path) -> Check:
    found = {name: str(version) for name, version in rp.manifests(root).items()}
    shown = ", ".join(f"{name} {version}" for name, version in sorted(found.items()))
    if len(set(found.values())) > 1:
        return Check("versions", MUST, False, f"package files name different versions: {shown}", "set the same version in each")
    return Check("versions", MUST, True, f"version is consistent ({shown})" if found else "no package file declares a version")


def _secret_files(root: Path) -> Check:
    hits = []
    for name in _git_out(root, "ls-files", "-z").split("\0"):
        path = Path(name)
        if name and is_sensitive_filename(path) and not path.name.lower().endswith(SAMPLE) and not TEST_PARTS & set(path.parts):
            hits.append(name)
    if hits:
        return Check("secret-files", MUST, False, f"files that usually hold secrets are committed: {', '.join(hits[:5])}",
                     "remove them from git and replace the secrets")
    return Check("secret-files", MUST, True, "no committed file has a name that usually means secrets")


def _records(root: Path) -> Check:
    if not (root / "docs" / "Master-Plan.md").is_file():
        return Check("records", MUST, True, "no Master-Plan to check")
    found = [f.message for f in vf.gate_plan(root) + vf.gate_fingerprints(root)]
    if found:
        return Check("records", MUST, False, "; ".join(found[:3]), "run `agtoosa verify`")
    return Check("records", MUST, True, "Master-Plan links and recorded evidence are intact")


def _issue_forms(root: Path) -> Check:
    folder = root / ".github" / "ISSUE_TEMPLATE"
    ok = (folder.is_dir() and any(folder.iterdir())) or bool(_present(root, ("issue_template",)))
    return Check("issue-forms", SHOULD, ok, "issue template found" if ok else "no issue template", "" if ok else "add .github/ISSUE_TEMPLATE/")


def _automation(root: Path) -> Check:
    folder = root / ".github" / "workflows"
    ok = (folder.is_dir() and any(p.suffix in (".yml", ".yaml") for p in folder.iterdir())) or any(
        (root / name).exists() for name in (".gitlab-ci.yml", ".circleci", "azure-pipelines.yml", "Jenkinsfile"))
    return Check("ci", SHOULD, ok, "CI is configured" if ok else "no CI configuration found", "" if ok else "run the tests on every change")


def _tag(root: Path) -> Check:
    versions = sorted({str(v) for v in rp.manifests(root).values()})
    if len(versions) != 1:
        return Check("tag", SHOULD, True, "no single version to look for")
    wanted = f"v{versions[0]}"
    ok = bool({wanted, versions[0]} & set(_git_out(root, "tag", "--list").split()))
    return Check("tag", SHOULD, ok, f"{wanted} is tagged" if ok else f"no local git tag for {wanted}",
                 "" if ok else "run `git fetch --tags`, or tag the release")


def _clean_tree(root: Path) -> Check:
    dirty = len(_git_out(root, "status", "--porcelain").splitlines())
    return Check("clean-tree", SHOULD, not dirty, f"{dirty} uncommitted change(s)" if dirty else "nothing is uncommitted",
                 "commit or drop them" if dirty else "")


CHECKLIST: List[Callable[[Path], Check]] = [
    _readme, _readme_links,
    _document("license", MUST, ("license", "licence", "copying"), "license"),
    _document("security", MUST, ("security",), "way to report a security problem"),
    _document("changelog", MUST, ("changelog", "history", "news"), "changelog"),
    _versions, _secret_files, _records,
    _document("support", SHOULD, ("support",), "support page"),
    _document("contributing", SHOULD, ("contributing", "agents"), "contributor guide"),
    _document("conduct", SHOULD, ("code_of_conduct",), "code of conduct"),
    _issue_forms, _automation, _tag, _clean_tree,
]


def launch_report(root: Path) -> Dict[str, object]:
    """``items`` has the same shape as a story's readiness, so one reader handles both."""
    checks = [check(root) for check in CHECKLIST]
    items = [{"severity": "critical" if c.need == MUST else "warning", "message": c.message, "fix": c.fix}
             for c in checks if not c.ok]
    return {"story": "all", "ready": not any(i["severity"] == "critical" for i in items), "items": items,
            "checks": [c._asdict() for c in checks]}
