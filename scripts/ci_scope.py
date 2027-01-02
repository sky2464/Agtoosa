"""Run in CI only the tests a change can break (DEV-400, DEV-401). Standard library only; nothing is installed.

    python scripts/ci_scope.py scope tests.txt  # choose the tests, and print GitHub job outputs
    python scripts/ci_scope.py shard 1/4        # the test files of one shard, one per line
    python scripts/ci_scope.py verdict          # one result for all jobs, from NEEDS

A pull request runs the tests that the Agtoosa graph links to its changes, once, on Linux. Windows and the
grammars join in only when the change touches what differs there. The full suite runs after the merge, when code
changed, and for a change to the test setup itself. Whatever cannot be worked out is full.
"""

import contextlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WORKFLOW = "pytest.yml"
SETUP = {"tests/conftest.py", ".github/workflows/pytest.yml", "scripts/ci_scope.py", "agtoosa/workflow/related_tests.py"}
WINDOWS = re.compile(r"os\.name|win32|msvcrt|killpg|start_new_session|platform\.system|\bwinreg\b|creationflags|PureWindows|\.ps1\b|\.cmd\b")
ALWAYS = {"scope", "lint"}


def _run(*argv: str) -> str:
    return subprocess.run(argv, check=True, capture_output=True, text=True, encoding="utf-8", timeout=120).stdout


def runs(repo: str, **filters: str) -> List[Dict[str, Any]]:
    """Finished runs of this workflow, newest first."""
    fields = [part for key, value in {**filters, "status": "completed", "per_page": "100"}.items() for part in ("-f", f"{key}={value}")]
    found = json.loads(_run("gh", "api", "--method", "GET", f"repos/{repo}/actions/workflows/{WORKFLOW}/runs", *fields))
    return [r for r in found["workflow_runs"] if r["conclusion"] in ("success", "failure")]


def passed_before(head: str, commits: Iterable[str], finished: List[Dict[str, Any]]) -> str:
    """The newest earlier commit whose run succeeded."""
    green = {r["head_sha"] for r in finished if r["conclusion"] == "success"}
    return next((c for c in commits if c != head and c in green), "")


def changed(start: str, head: str) -> List[str]:
    """Both sides of a rename are listed."""
    return [p for p in _run("git", "diff", "-z", "--no-renames", "--name-only", start, head).split("\0") if p]


def edited_lines(start: str, head: str, path: str) -> str:
    diff = _run("git", "diff", "-U0", "--no-renames", start, head, "--", path)
    return "\n".join(line[1:] for line in diff.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---"))


def is_setup(start: str, head: str, path: str) -> bool:
    """A change to how tests run. A new version number in pyproject.toml is not one."""
    if path == "pyproject.toml":
        return any(line.strip() and not line.startswith("version = ") for line in edited_lines(start, head, path).splitlines())
    return path in SETUP


def plan(mode: str, tests: Iterable[str] = (), windows: bool = True, grammars: bool = True) -> Dict[str, Any]:
    full = mode == "full"
    return {"mode": mode, "tests": ["tests"] if full else sorted(tests), "windows": windows, "grammars": grammars,
            "pythons": ["3.11", "3.13"] if full else ["3.13"], "shards": [1, 2, 3, 4] if full else [1]}


def select(start: str) -> Optional[List[str]]:
    """The tests the graph links to what changed since ``start``, or None when it cannot tell."""
    from agtoosa.workflow import testing_scope
    with contextlib.redirect_stdout(sys.stderr):  # stdout holds the job outputs
        found = testing_scope.decide(Path.cwd(), base_ref=start)
    print(f"{found['reason']} {found.get('note', '')}".strip(), file=sys.stderr)
    return found["tests"] if found.get("chosen_by") == "graph" else None


def decide(env: Mapping[str, str]) -> Dict[str, Any]:
    """The plan for this event. Windows never blocks a pull request; main runs it after the merge (DEV-421)."""
    chosen = _decide(env)
    if env.get("EVENT") == "pull_request":
        chosen["windows"] = False
    return chosen


def _decide(env: Mapping[str, str]) -> Dict[str, Any]:
    head, repo = env["HEAD_SHA"], env["GITHUB_REPOSITORY"]
    on_main = runs(repo, event="push", branch="main")
    if env["EVENT"] == "pull_request":
        if on_main and on_main[0]["conclusion"] == "failure":
            print("The last run on main failed, so this pull request must pass everything.", file=sys.stderr)
            return plan("full")
        commits = _run("git", "rev-list", "--first-parent", f"{env['BASE_SHA']}..{head}").split()
        start = passed_before(head, commits, runs(repo, event="pull_request", branch=env["HEAD_BRANCH"])) \
            or _run("git", "merge-base", env["BASE_SHA"], head).strip()
    elif env["EVENT"] == "push":
        start = passed_before(head, _run("git", "rev-list", "--first-parent", "-50", head).split(), on_main)
    else:
        return plan("full")
    files = changed(start, head) if start else []
    setup = [p for p in files if is_setup(start, head, p)]
    code = [p for p in files if not p.startswith(("docs/", "Formula/")) and not ("/" not in p and p.endswith(".md"))]
    if not files or setup or (env["EVENT"] == "push" and code):
        print(f"Everything runs: {', '.join((setup or code)[:5]) or 'no earlier run to compare with'}", file=sys.stderr)
        return plan("full")
    tests = select(start)
    if tests is None:
        return plan("full")
    source = [p for p in files if p.endswith((".py", ".ps1", ".cmd", ".bat"))]
    return plan("related", tests, grammars=bool(tests) and any(p.startswith("agtoosa/parser/") for p in files),
                windows=bool(tests) and any(WINDOWS.search(edited_lines(start, head, p)) or not p.endswith(".py") for p in source))


def shard(files: Iterable[Path], index: int, count: int) -> List[Path]:
    """Split by size, largest first, so each file is in exactly one shard and new files need no list."""
    if not 1 <= index <= count:
        raise ValueError(f"shard {index}/{count} does not exist")
    parts: List[List[Path]] = [[] for _ in range(count)]
    weights = [0] * count
    for path in sorted(files, key=lambda p: (-p.read_bytes().count(b"def test"), p.as_posix())):
        lightest = weights.index(min(weights))
        parts[lightest].append(path)
        weights[lightest] += path.read_bytes().count(b"def test") + 1
    return sorted(parts[index - 1])


def verdict(needs: Mapping[str, Mapping[str, Any]]) -> Dict[str, str]:
    """Jobs that did not do what the scope asked for, with their result. Empty means the change passed."""
    outputs = needs.get("scope", {}).get("outputs") or {}
    if outputs.get("mode") not in ("full", "related"):
        return {"scope": "made no choice"}
    wanted = ALWAYS | {job for job, flag in (("pytest", "any"), ("windows", "windows"), ("grammars", "grammars")) if outputs.get(flag) != "false"}
    missing = {job: "not reported" for job in wanted - set(needs)}
    return {**missing, **{job: info.get("result", "") for job, info in needs.items()
                          if info.get("result") != "success" and not (job not in wanted and info.get("result") == "skipped")}}


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "scope":
        try:
            chosen = decide(os.environ)
        except Exception as exc:  # any surprise here must mean more tests, never fewer
            print(f"The change could not be read ({type(exc).__name__}: {exc}); running everything.", file=sys.stderr)
            chosen = plan("full")
        tests = chosen.pop("tests")
        Path(args[1]).write_text("".join(f"{t}\n" for t in tests), encoding="utf-8")
        for key, value in {**chosen, "any": bool(tests)}.items():
            print(f"{key}={value if isinstance(value, str) else json.dumps(value)}")
        return 0
    if len(args) == 2 and args[0] == "shard":
        index, count = (int(n) for n in args[1].split("/"))
        for path in shard((ROOT / "tests").rglob("test_*.py"), index, count):
            print(path.relative_to(ROOT).as_posix())
        return 0
    if args == ["verdict"]:
        problems = verdict(json.loads(os.environ["NEEDS"]))
        for job, result in sorted(problems.items()):
            print(f"{job}: {result}")
        print("Some jobs did not pass." if problems else "Every job this change needs passed.")
        return 1 if problems else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
