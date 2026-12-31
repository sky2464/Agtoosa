"""Logical-unit revert (DEV-231): undo a story, a phase or a task, not a commit hash.

A unit resolves to commits through the ``Task:`` trailer that ``agtoosa build --done`` writes, then
through the story-tagged subject (``DEV-n: ...``). Dry-run is the default. Applying creates revert
commits, never rewrites history, refuses a dirty tree and aborts cleanly on a conflict.

Units: ``DEV-12`` (all of the story), ``DEV-12:Task 1.2`` (one task), ``DEV-12:phase-1`` (every ``Task 1.*``).
"""

import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

STORY = re.compile(r"^(DEV-\d+[a-z]?)(?::(.+))?$")
TASK_LINE = re.compile(r"^- \[[xX]\] +\*\*(Task +[\d.]+)\*\*", re.MULTILINE)


class RevertError(ValueError):
    pass


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def parse_unit(unit: str) -> Tuple[str, str, str]:
    """Return (story, kind, selector) with kind in story, task, phase."""
    m = STORY.match((unit or "").strip())
    if not m:
        raise RevertError("expected DEV-n, DEV-n:Task 1.2 or DEV-n:phase-1")
    story, sel = m.group(1), (m.group(2) or "").strip()
    if not sel:
        return story, "story", ""
    pm = re.fullmatch(r"phase[- ]?(\d+)", sel, re.IGNORECASE)
    if pm:
        return story, "phase", pm.group(1)
    tm = re.fullmatch(r"(?:task\s*)?([\d.]+)", sel, re.IGNORECASE)
    if tm:
        return story, "task", f"Task {tm.group(1)}"
    raise RevertError(f"cannot read unit selector '{sel}'")


def _commits(root: Path) -> List[Dict[str, Any]]:
    """Newest first: sha, subject, task trailer, files."""
    if _git(root, "rev-parse", "--is-inside-work-tree").returncode != 0:
        raise RevertError("not a git repository")
    head = _git(root, "log", "--format=%H%x1f%P%x1f%s%x1f%(trailers:key=Task,valueonly,separator=%x1d)")
    rows = []
    for line in head.stdout.split("\n"):
        parts = line.split("\x1f")
        if len(parts) == 4:
            rows.append(parts)
    files: Dict[str, List[str]] = {}
    current = ""
    for line in _git(root, "log", "--name-only", "--format=\x1e%H").stdout.split("\n"):
        if line.startswith("\x1e"):
            current = line[1:]
            files[current] = []
        elif line and current:
            files[current].append(line)
    return [{"sha": sha, "short": sha[:7], "merge": len(parents.split()) > 1, "subject": subject.strip(),
             "task": task.split("\x1d")[0].strip(), "files": sorted(set(files.get(sha, [])))}
            for sha, parents, subject, task in rows]


def resolve_unit(root: Path, unit: str) -> Dict[str, Any]:
    story, kind, sel = parse_unit(unit)
    commits = _commits(root)
    mine: List[Dict[str, Any]] = []
    for c in commits:
        if not c["subject"].startswith(f"{story}:"):
            continue
        if kind == "story":
            mine.append(c)
        elif kind == "task" and c["task"] == sel:
            mine.append(c)
        elif kind == "phase" and re.match(rf"Task +{sel}\.", c["task"]):
            mine.append(c)
    shas = {c["sha"] for c in mine}
    newest_index = {c["sha"]: i for i, c in enumerate(commits)}
    interleaved = []
    if mine:
        oldest = max(newest_index[c["sha"]] for c in mine)
        touched = {f for c in mine for f in c["files"]}
        for c in commits[:oldest]:
            if c["sha"] not in shas and touched & set(c["files"]):
                interleaved.append({"commit": c["short"], "subject": c["subject"], "files": sorted(touched & set(c["files"]))})
    return {"unit": unit, "story": story, "kind": kind, "selector": sel,
            "commits": [{"commit": c["short"], "subject": c["subject"], "task": c["task"], "merge": c["merge"]} for c in mine],
            "interleaved": interleaved, "order": [c["sha"] for c in mine]}


def _reopen(root: Path, story: str, kind: str, sel: str, tasks: List[str]) -> Optional[Path]:
    from agtoosa.workflow import spec_authoring as sa
    path = sa.find_spec(root, story)
    text = path.read_text(encoding="utf-8")
    labels = tasks if kind == "task" else [m for m in TASK_LINE.findall(text)
                                           if kind == "story" or re.match(rf"Task +{sel}\.", m)]
    changed = text
    for label in set(labels):
        changed = re.sub(rf"^- \[[xX]\] +(\*\*{re.escape(label)}\*\*)", r"- [ ] \1", changed, flags=re.MULTILINE)
    changed = re.sub(r"(\*\*Status:\*\*)[^\n]*", r"\1 Reopened  ", changed, count=1)
    if changed == text:
        return None
    path.write_text(changed, encoding="utf-8")
    return path


def revert(root: Path, unit: str, apply: bool = False) -> Dict[str, Any]:
    plan = resolve_unit(root, unit)
    if not plan["commits"]:
        raise RevertError(f"no commits resolve to {unit}; nothing to revert")
    merges = [c for c in plan["commits"] if c["merge"]]
    if merges:
        raise RevertError("refusing: merge commit(s) in the unit, revert them by hand: " + ", ".join(c["commit"] for c in merges))
    plan["applied"] = False
    plan["dry_run"] = not apply
    if not apply:
        return plan
    if _git(root, "status", "--porcelain").stdout.strip():
        raise RevertError("refusing: the working tree is not clean; commit or stash first")
    done = []
    for sha in plan["order"]:  # newest first, so each revert applies on top of the last
        res = _git(root, "revert", "--no-edit", sha)
        if res.returncode != 0:
            conflicts = [l for l in _git(root, "diff", "--name-only", "--diff-filter=U").stdout.splitlines() if l]
            _git(root, "revert", "--abort")
            for undo in reversed(done):  # leave the branch exactly as it was found
                _git(root, "reset", "--hard", f"{undo}^")
            raise RevertError(f"conflict reverting {sha[:7]}; nothing was changed. Conflicting files: "
                              + (", ".join(conflicts) or "unknown") + ". Resolve by hand.")
        done.append(_git(root, "rev-parse", "HEAD").stdout.strip())
    tasks = [c["task"] for c in plan["commits"] if c["task"]]
    reopened = _reopen(root, plan["story"], plan["kind"], plan["selector"], tasks)
    if reopened:
        _git(root, "add", "--", reopened.relative_to(root).as_posix())
        _git(root, "commit", "-m", f"{plan['story']}: reopen after revert of {unit}")
    plan.update({"applied": True, "reopened": bool(reopened), "head": _git(root, "rev-parse", "--short", "HEAD").stdout.strip()})
    return plan
