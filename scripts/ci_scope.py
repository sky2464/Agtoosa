"""Decide how much of the test workflow a change needs (DEV-400). Standard library only; CI runs it uninstalled.

    python scripts/ci_scope.py scope            # light or full, as GitHub job outputs
    python scripts/ci_scope.py shard 1/3        # the test files of one shard, one per line
    python scripts/ci_scope.py verdict          # one result for all jobs, from NEEDS and MODE

A light run is the whole suite once on Linux. It is enough when only documents or the Homebrew formula changed:
many tests read those files, but they read them the same way everywhere. Whatever cannot be worked out is full.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Set

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = "pytest.yml"
PYTHONS = {"full": ["3.11", "3.13"], "light": ["3.13"]}
LIGHT_JOBS = {"scope", "pytest", "lint"}  # the others may be skipped by a light run


def is_light(path: str) -> bool:
    return path.startswith(("docs/", "Formula/")) or ("/" not in path and path.endswith(".md"))


def _run(*argv: str) -> str:
    return subprocess.run(argv, check=True, capture_output=True, text=True, encoding="utf-8", timeout=120).stdout


def start_of(base: str, head: str, green: Set[str]) -> str:
    """The newest earlier commit of this pull request that passed, or where the pull request left its base."""
    for commit in _run("git", "rev-list", "--first-parent", f"{base}..{head}").split():
        if commit != head and commit in green:
            return commit
    return _run("git", "merge-base", base, head).strip()


def changed(start: str, head: str) -> List[str]:
    """Both sides of a rename are listed, so code moved into docs/ still counts as a code change."""
    return [p for p in _run("git", "diff", "-z", "--no-renames", "--name-only", start, head).split("\0") if p]


def green_commits(repo: str, branch: str) -> Set[str]:
    """Commits whose pull request run of this workflow succeeded."""
    out = _run("gh", "api", "--method", "GET", f"repos/{repo}/actions/workflows/{WORKFLOW}/runs", "-f", "event=pull_request",
               "-f", "status=success", "-f", f"branch={branch}", "-f", "per_page=100", "--jq", ".workflow_runs[].head_sha")
    return set(out.split())


def decide(env: Mapping[str, str]) -> str:
    if env.get("EVENT") != "pull_request":
        return "full"
    base, head = env["BASE_SHA"], env["HEAD_SHA"]
    try:
        green = green_commits(env["GITHUB_REPOSITORY"], env["HEAD_BRANCH"])
    except (OSError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Earlier runs could not be read ({type(exc).__name__}); comparing the whole pull request.", file=sys.stderr)
        green = set()
    start = start_of(base, head, green)
    files = changed(start, head)
    heavy = [p for p in files if not is_light(p)]
    print(f"{len(files)} file(s) changed since {start[:10]}; {len(heavy)} need every job: {', '.join(heavy[:5])}", file=sys.stderr)
    return "light" if files and not heavy else "full"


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


def verdict(needs: Mapping[str, Mapping[str, str]], mode: str) -> Dict[str, str]:
    """Jobs that did not do what the scope asked for, with their result. Empty means the change passed."""
    if mode not in PYTHONS:
        return {"scope": f"unknown mode {mode!r}"}
    missing = {job: "not reported" for job in LIGHT_JOBS - set(needs)}
    allowed = lambda job: {"success", "skipped"} if mode == "light" and job not in LIGHT_JOBS else {"success"}  # noqa: E731
    return {**missing, **{job: info.get("result", "") for job, info in needs.items() if info.get("result") not in allowed(job)}}


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args == ["scope"]:
        try:
            mode = decide(os.environ)
        except (OSError, KeyError, subprocess.SubprocessError) as exc:
            print(f"The change could not be read ({type(exc).__name__}: {exc}); running everything.", file=sys.stderr)
            mode = "full"
        print(f"mode={mode}\npythons={json.dumps(PYTHONS[mode])}")
        return 0
    if len(args) == 2 and args[0] == "shard":
        index, count = (int(n) for n in args[1].split("/"))
        for path in shard((ROOT / "tests").rglob("test_*.py"), index, count):
            print(path.relative_to(ROOT).as_posix())
        return 0
    if args == ["verdict"]:
        problems = verdict(json.loads(os.environ["NEEDS"]), os.environ.get("MODE", ""))
        for job, result in sorted(problems.items()):
            print(f"{job}: {result}")
        print("Some jobs did not pass." if problems else f"All jobs of this {os.environ.get('MODE')} run passed.")
        return 1 if problems else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
