"""Right-sized testing: tests only when needed or asked (DEV-184).

Decides, from the changed files, whether a change needs tests run, and which tests are the relevant ones.
Docs, config and test-only changes do not need the suite; source changes do; an explicit ask always wins.
The decision names its reason so it can be checked, and unknown file types count as code (the safe side).
"""

import re
import subprocess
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


def changed_files(root: Path) -> Optional[List[str]]:
    try:
        run = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=True).stdout  # noqa: E731
        tracked = run("diff", "--name-only", "HEAD").split("\n")
        untracked = run("ls-files", "--others", "--exclude-standard").split("\n")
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


def decide(root: Path, files: Optional[List[str]] = None, ask: bool = False, skip: bool = False) -> Dict[str, Any]:
    files = files if files is not None else changed_files(root)
    if files is None:
        return {"verdict": "unknown", "reason": "not a git repository and no files given; cannot tell what changed", "files": {},
                "tests": [], "run": "run the suite if unsure"}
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
    run = "pytest " + " ".join(dict.fromkeys(tests)) if tests else ("run the full suite (no related tests found)" if verdict == "required" else "")
    return {"verdict": verdict, "reason": reason, "files": {k: v for k, v in kinds.items() if v},
            "tests": list(dict.fromkeys(tests)), "run": run}
