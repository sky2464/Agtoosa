"""Right-sized testing: tests only when needed or asked (DEV-184).

Decides, from the changed files, whether a change needs tests run, and which tests are the relevant ones.
Docs, config and test-only changes do not need the suite; source changes do; an explicit ask always wins.
The decision names its reason so it can be checked, and unknown file types count as code (the safe side).

With a base ref the whole branch counts, and ``run`` starts the chosen tests and remembers a pass by a
fingerprint of the code, so the same code is not tested twice on one machine (DEV-399). CI runs every test.
"""

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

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


def decide(root: Path, files: Optional[List[str]] = None, ask: bool = False, skip: bool = False,
           base_ref: Optional[str] = None) -> Dict[str, Any]:
    from_git = files is None
    why = "not a git repository and no files given; cannot tell what changed"
    if files is None and base_ref:
        from agtoosa.workflow.change_base import find_change_base
        base = find_change_base(root, base_ref)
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
    tests = kinds["test"] + related_tests(root, kinds["code"]) if verdict == "required" else []
    if from_git:  # a deleted test, a fixture or a helper cannot be run
        tests = [t for t in tests if (root / t).is_file() and re.match(r"^(test_.*|.*_test)\.py$", Path(t).name)]
    run = "pytest " + " ".join(dict.fromkeys(tests)) if tests else ("run the full suite (no related tests found)" if verdict == "required" else "")
    return {"verdict": verdict, "reason": reason, "files": {k: v for k, v in kinds.items() if v},
            "tests": list(dict.fromkeys(tests)), "run": run}


def _python(root: Path) -> str:
    for rel in (".venv/bin/python", ".venv/Scripts/python.exe"):
        if (root / rel).is_file():
            return (root / rel).as_posix()
    if importlib.util.find_spec("pytest"):
        return sys.executable
    return shutil.which("python3") or shutil.which("python") or sys.executable


def fingerprint(root: Path, argv: List[str]) -> str:
    """Identify the command and the content of every file that is not documentation. Empty outside Git."""
    try:
        listing = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root,
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    digest = hashlib.sha256(json.dumps(argv).encode("utf-8"))
    for rel in sorted(set(filter(None, listing.split("\0")))):
        path = root / rel
        if classify(rel) != "docs" and path.is_file():
            digest.update(rel.encode("utf-8", "replace") + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def run_tests(root: Path, tests: List[str], quiet: bool = False) -> Dict[str, Any]:
    """Run these test files unless they already passed on exactly this code. Only a pass is remembered."""
    argv = [_python(root), "-m", "pytest", "-q", *tests]
    record = root / ".agtoosa" / "test-scope.json"
    before = fingerprint(root, argv)
    try:
        passed = json.loads(record.read_text(encoding="utf-8")).get("passed")
    except (OSError, ValueError, AttributeError):
        passed = None
    if before and passed == before:
        return {"ran": False, "exit_code": 0}
    done = subprocess.run(argv, cwd=root, stdout=subprocess.PIPE if quiet else None, text=True, encoding="utf-8", errors="replace")
    code = done.returncode
    if quiet:
        print(done.stdout, file=sys.stderr)
    if code == 0 and before and fingerprint(root, argv) == before:  # an edit during the run was not tested
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps({"passed": before}) + "\n", encoding="utf-8")
    return {"ran": True, "exit_code": code}
