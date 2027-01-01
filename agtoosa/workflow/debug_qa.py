"""Guided debugging and AC-mapped QA (DEV-229).

``debug`` keeps a six-phase session on disk: feedback loop, reproduce, minimise, hypothesise, fix,
regression-test. ``qa`` maps each acceptance criterion to test ids, runs them and records every run
in the evidence ledger (DEV-217), so QA output is evidence, and failing criteria become bug tasks.
"""

import ast
from agtoosa.core import criteria as criterion_reader
import datetime
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import evidence as ev
from agtoosa.core.local_process import command_argv
from agtoosa.core.security import redact_secrets
from agtoosa.workflow import build_loop as bl

PHASES = ["Build a feedback loop", "Reproduce", "Minimise", "Hypothesise", "Fix", "Regression-test"]
QUICK_PHASES = 3
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")
AC_ID = criterion_reader.REFERENCE


class DebugQAError(ValueError):
    pass


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- debug ---------------------------------------------------------------------------------------

def _dbg_path(root: Path, slug: str) -> Path:
    if not SLUG.match(slug or ""):
        raise DebugQAError("session name must be lowercase letters, digits and dashes")
    return root / ".agtoosa" / "debug" / f"{slug}.json"


def _load(root: Path, slug: str) -> Dict[str, Any]:
    path = _dbg_path(root, slug)
    if not path.is_file():
        raise DebugQAError(f"no debug session '{slug}'; start one with `agtoosa debug start {slug}`")
    return json.loads(path.read_text(encoding="utf-8"))


def _save(root: Path, session: Dict[str, Any]) -> None:
    path = _dbg_path(root, session["slug"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(session, indent=2) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(render(session), encoding="utf-8")


def start(root: Path, slug: str, mode: str = "quick", problem: str = "") -> Dict[str, Any]:
    if mode not in ("quick", "deep"):
        raise DebugQAError("mode must be quick or deep")
    if _dbg_path(root, slug).exists():
        raise DebugQAError(f"session '{slug}' already exists")
    session = {"slug": slug, "mode": mode, "problem": " ".join(redact_secrets(problem).split()), "started": _now(),
               "phases": [{"n": i, "name": n, "done": False, "notes": ""} for i, n in enumerate(PHASES, 1)],
               "repro": None, "regression_test": None, "instrumentation": []}
    _save(root, session)
    return status(session)


def phase(root: Path, slug: str, n: int, notes: str) -> Dict[str, Any]:
    session = _load(root, slug)
    if not 1 <= n <= len(PHASES):
        raise DebugQAError(f"phase must be 1 to {len(PHASES)}")
    if session["mode"] == "quick" and n > QUICK_PHASES:
        raise DebugQAError(f"quick mode covers phases 1 to {QUICK_PHASES}; start a deep session for phase {n}")
    if not any(w for w in notes.split()):
        raise DebugQAError("notes are required: say what you learned in this phase")
    if n > 1 and not session["phases"][n - 2]["done"]:
        raise DebugQAError(f"finish phase {n - 1} ({PHASES[n - 2]}) first")
    if n == 2 and not session["repro"]:
        raise DebugQAError("record the reproduction first: `agtoosa debug repro <name> \"<command>\"`")
    session["phases"][n - 1].update(done=True, notes=" ".join(redact_secrets(notes).split())[:600])
    _save(root, session)
    return status(session)


def repro(root: Path, slug: str, command: str, timeout: int = 300) -> Dict[str, Any]:
    """Run the minimal repro (no shell). A repro must fail; one that passes proves nothing."""
    session = _load(root, slug)
    argv = command_argv(command)
    if not argv:
        raise DebugQAError("a repro command is required")
    try:
        res = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        code, tail = res.returncode, "\n".join((res.stdout + res.stderr).strip().splitlines()[-5:])
    except (OSError, subprocess.TimeoutExpired) as exc:
        code, tail = 127, type(exc).__name__
    session["repro"] = {"command": redact_secrets(" ".join(argv)), "exit_code": code, "tail": redact_secrets(tail)[:400], "at": _now()}
    _save(root, session)
    if code == 0:
        raise DebugQAError("the repro command passed (exit 0), so it does not reproduce the bug; narrow it until it fails")
    return status(session)


def link_test(root: Path, slug: str, test_id: str) -> Dict[str, Any]:
    session = _load(root, slug)
    file_part = test_id.split("::")[0]
    if not file_part or not (root / file_part).is_file():
        raise DebugQAError(f"regression test file not found: {file_part or test_id}")
    session["regression_test"] = test_id
    _save(root, session)
    return status(session)


def instrument(root: Path, slug: str, note: str) -> Dict[str, Any]:
    session = _load(root, slug)
    session["instrumentation"].append(" ".join(redact_secrets(note).split())[:300])
    _save(root, session)
    return status(session)


def status(session: Dict[str, Any]) -> Dict[str, Any]:
    needed = QUICK_PHASES if session["mode"] == "quick" else len(PHASES)
    missing = [f"phase {p['n']} {p['name']}" for p in session["phases"][:needed] if not p["done"]]
    if not session["repro"]:
        missing.append("a recorded repro")
    if session["mode"] == "deep":
        if not session["regression_test"]:
            missing.append("a regression test link")
        if not session["instrumentation"]:
            missing.append("instrumentation notes")
    return {"slug": session["slug"], "mode": session["mode"], "complete": not missing, "missing": missing,
            "repro": session["repro"], "regression_test": session["regression_test"]}


def render(session: Dict[str, Any]) -> str:
    lines = [f"# Debug session: {session['slug']} ({session['mode']})", "", f"Problem: {session['problem'] or '(not stated)'}", ""]
    for p in session["phases"]:
        lines.append(f"{'- [x]' if p['done'] else '- [ ]'} **{p['n']}. {p['name']}**" + (f": {p['notes']}" if p["notes"] else ""))
    r = session["repro"]
    lines += ["", "## Minimal repro", f"`{r['command']}` exit {r['exit_code']} at {r['at']}" if r else "(none yet)",
              "", "## Regression test", session["regression_test"] or "(none yet)"]
    if session["instrumentation"]:
        lines += ["", "## Instrumentation", *[f"- {i}" for i in session["instrumentation"]]]
    return "\n".join(lines) + "\n"


# --- qa ------------------------------------------------------------------------------------------

def _qa_path(root: Path, story: str) -> Path:
    if not re.match(r"^DEV-\d+[a-z]?$", story or ""):
        raise DebugQAError("expected a story id like DEV-012")
    return root / ".agtoosa" / "qa" / f"{story}.json"


def discover_tests(root: Path, story: str) -> Dict[str, List[str]]:
    """Test functions that name an AC, in files that name the story."""
    found: Dict[str, List[str]] = {}
    tests = root / "tests"
    for path in sorted(tests.rglob("test_*.py")) if tests.is_dir() else []:
        text = path.read_text(encoding="utf-8", errors="replace")
        if story not in text:
            continue
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                segment = ast.get_source_segment(text, node) or ""
                for ac in set(AC_ID.findall(segment)):
                    found.setdefault(ac, []).append(f"{path.relative_to(root).as_posix()}::{node.name}")
    return found


def plan(root: Path, story: str, mapping: Optional[Dict[str, List[str]]] = None, smoke: Optional[List[str]] = None,
         categories: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    acs = [o["id"] for o in ev.obligations(root, story)]
    if not acs:
        raise DebugQAError(f"{story} has no acceptance criteria")
    discovered = discover_tests(root, story)
    path = _qa_path(root, story)
    old = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"acs": {}}
    rows: Dict[str, Any] = {}
    for ac in acs:
        prev = old["acs"].get(ac, {})
        tests = sorted(set((mapping or {}).get(ac, []) + discovered.get(ac, []) + prev.get("tests", [])))
        rows[ac] = {"tests": tests, "category": (categories or {}).get(ac) or prev.get("category") or _category(tests),
                    "smoke": ac in (smoke or []) or bool(prev.get("smoke"))}
    data = {"story": story, "acs": rows, "planned_at": _now()}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    data["uncovered"] = [ac for ac, r in rows.items() if not r["tests"]]
    return data


def _category(tests: List[str]) -> str:
    if not tests:
        return "none"
    joined = " ".join(tests).lower()
    return "integration" if any(k in joined for k in ("integration", "e2e", "cli")) else "unit"


def run(root: Path, story: str, smoke_only: bool = False, timeout: int = 900) -> Dict[str, Any]:
    path = _qa_path(root, story)
    if not path.is_file():
        raise DebugQAError(f"no QA plan for {story}; run `agtoosa qa plan {story}` first")
    data = json.loads(path.read_text(encoding="utf-8"))
    results, defects = {}, []
    for ac, row in data["acs"].items():
        if smoke_only and not row["smoke"]:
            continue
        if not row["tests"]:
            results[ac] = {"state": "uncovered", "tests": []}
            continue
        command = f"{shlex.quote(sys.executable)} -m pytest {' '.join(shlex.quote(t) for t in row['tests'])} -q"
        entry = ev.run(root, story, ac, command, timeout=timeout)
        passed = entry["exit_code"] == 0
        results[ac] = {"state": "passed" if passed else "failed", "tests": row["tests"], "exit_code": entry["exit_code"]}
        if not passed:
            title = f"{story} {ac} failing in QA run"
            plan_text = (root / "docs" / "Master-Plan.md").read_text(encoding="utf-8") if (root / "docs" / "Master-Plan.md").is_file() else ""
            if title not in plan_text:
                defects.append(bl.add_task(root, title, kind="bug")["task"])
    counts = {s: sum(1 for r in results.values() if r["state"] == s) for s in ("passed", "failed", "uncovered")}
    return {"story": story, "results": results, "counts": counts, "defects": defects,
            "coverage": f"{counts['passed']}/{len(results)} criteria passing",
            "uncovered": [ac for ac, r in results.items() if r["state"] == "uncovered"]}


def select_regression(store: Any, root: Path, changed_files: List[str], depth: int = 3, limit: int = 40) -> Dict[str, Any]:
    """Tests that sit in the blast radius of the changed files' symbols."""
    from agtoosa.graph.query import compute_impact
    changed = set(changed_files)
    symbols = [n for n in store.get_all_nodes() if n["path"] in changed and n["node_type"] in ("function", "class")][:limit]
    tests: Dict[str, List[str]] = {}
    for sym in symbols:
        impact = compute_impact(store, sym["id"], max_depth=depth)
        for hit in (impact or {}).get("impacted", []):
            if hit["path"].startswith("tests/") or hit["path"].startswith("test_"):
                name = hit["name"] if hit["node_type"] == "function" else ""
                tests.setdefault(hit["path"], [])
                if name and name not in tests[hit["path"]]:
                    tests[hit["path"]].append(name)
    ids = sorted(f"{p}::{n}" if n else p for p, names in tests.items() for n in (names or [""]))
    return {"changed": sorted(changed), "symbols_checked": len(symbols), "tests": ids,
            "files": sorted(tests)}
