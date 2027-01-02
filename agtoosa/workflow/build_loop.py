"""Build one thin slice at a time, and capture small tasks without a spec (DEV-228).

A task is ticked only after its test command passes, and the tick, the evidence line and the
slice the caller staged go into one story-tagged commit. All state lives in the spec file, so an
aborted build resumes at the first unticked task.
"""

import datetime
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.core.local_process import command_argv
from agtoosa.security import approvals
from agtoosa.core.security import is_sensitive_filename, redact_secrets
from agtoosa.workflow import run_metrics

STORY_ID = re.compile(r"^DEV-\d+[a-z]?$")
OPEN_TASK = re.compile(r"^- \[ \] +(?:\*\*(Task +[\d.]+)\*\*: *)?(.+)$", re.MULTILINE)
ANY_TASK = re.compile(r"^- \[[ xX]\] ", re.MULTILINE)
STATUS_LINE = re.compile(r"^>?\s*\*\*Status:\*\*\s*([^\n]*)$", re.MULTILINE)
TASK_ID = re.compile(r"\bTASK-(\d+)\b")
LEAVE_ALONE = re.compile(r"\bLeave alone:.*?(?=\b(?:Test|Done when|Criteria):|$)", re.IGNORECASE)
TASK_TYPES = ("bug", "chore", "follow-up")
READY = ("build-ready", "in progress", "approved")


class BuildError(ValueError):
    pass


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def _line(text: str) -> str:
    return " ".join(str(text or "").split())


def find_spec(root: Path, story_id: str) -> Path:
    if not STORY_ID.match(story_id or ""):
        raise BuildError("expected a story id like DEV-012")
    specs = root / "docs" / "specs"
    matches = sorted(specs.glob(f"spec-{story_id}-*.md")) + sorted(specs.glob(f"spec-{story_id}.md"))
    if not matches:
        raise BuildError(f"no spec found for {story_id} in docs/specs")
    return matches[0]


def status_of(text: str) -> str:
    m = STATUS_LINE.search(text)
    return m.group(1).strip() if m else ""


def next_task(root: Path, story_id: str) -> Dict[str, Any]:
    text = find_spec(root, story_id).read_text(encoding="utf-8")
    total = len(ANY_TASK.findall(text))
    if not total:
        raise BuildError(f"{story_id} has no tasks; add `- [ ] **Task 1.1**: ...` lines first")
    remaining = OPEN_TASK.findall(text)
    if not remaining:
        return {"story": story_id, "task": None, "open": 0, "total": total, "status": status_of(text)}
    label, desc = remaining[0]
    return {"story": story_id, "task": label or desc.strip(), "description": desc.strip(),
            "open": len(remaining), "total": total, "status": status_of(text)}


def tick_task(text: str, label: Optional[str], evidence: str) -> str:
    """Tick one open task (``label`` like ``Task 1.2``, or the first one) and add its evidence line."""
    match = next((m for m in OPEN_TASK.finditer(text) if label is None or " ".join((m.group(1) or "").split()) == label), None)
    if match is None:
        raise BuildError(f"no open task {label or ''}".rstrip())
    text = text[: match.start()] + match.group(0).replace("- [ ]", "- [x]", 1) + text[match.end():]
    heading = re.search(r"^## Evidence[ \t]*\n", text, re.MULTILINE)
    if heading:
        end = text.find("\n## ", heading.end())
        end = len(text) if end == -1 else end
        return text[:end].rstrip("\n") + "\n" + evidence + "\n" + text[end:]
    return text.rstrip("\n") + f"\n\n## Evidence\n\n{evidence}\n"


def plan_progress(plan_text: str, story_id: str, done: int, total: int) -> str:
    """The Master-Plan text with this story's status cell showing task progress."""
    progress = "Tasks complete" if done == total else f"In progress ({done}/{total})"
    return re.sub(rf"^(\| *{story_id} *\|[^|\n]*\|)[^|\n]*(\|)", lambda m: f"{m.group(1)} {progress} {m.group(2)}",
                  plan_text, count=1, flags=re.MULTILINE)


def is_ready(status: str) -> bool:
    return status.lower().startswith(READY)


def readiness_problem(root: Path, story_id: str) -> str:
    """Why work on a story may not start: not ready, no valid signature, or a decision still open. Empty when it may."""
    from agtoosa.workflow import spec_quality
    try:
        path = find_spec(root, story_id)
    except BuildError as exc:
        return str(exc)
    text = path.read_text(encoding="utf-8")
    held = spec_quality.open_blockers(text)
    if held:
        return f"{story_id} has an open decision: {held[0]}"
    if not is_ready(status_of(text)):
        return f"{story_id} is not build-ready"
    return approvals.spec_signature(root, story_id, path).problem or ""


_CRITERION = re.compile(r"\bAC-\d+\b")


def proven_criteria(root: Path, story_id: str, task_text: str, argv: List[str]) -> List[str]:
    """Criteria a passing test proves: those the task names, plus those its test files cite (DEV-422)."""
    found = set(_CRITERION.findall(task_text or ""))
    cite = re.compile(rf"#.*\b{re.escape(story_id)}\b(.*)")
    for arg in argv:
        path = (root / arg.split("::")[0]).resolve()
        if not arg.startswith("-") and path.is_file() and path.suffix == ".py" and path.is_relative_to(root.resolve()):
            for match in cite.finditer(path.read_text(encoding="utf-8", errors="replace")):
                found.update(_CRITERION.findall(match.group(1)))
    return sorted(found, key=lambda c: int(c.split("-")[1]))


def _record_proof(root: Path, story_id: str, task_text: str, argv: List[str], command: str, tail: str) -> List[str]:
    from agtoosa.core import evidence
    recorded = []
    for criterion in proven_criteria(root, story_id, task_text, argv):
        try:
            evidence.record_passed(root, story_id, criterion, command, tail)
            recorded.append(criterion)
        except evidence.EvidenceError:
            continue  # a criterion the spec does not have is never recorded
    return recorded


def _may_complete(root: Path, story_id: str, test_command: str, expedite: bool) -> Tuple[Path, Dict[str, Any], List[str]]:
    """The spec, its next task and the test to run, or the reason the task cannot be finished now."""
    path = find_spec(root, story_id)
    info = next_task(root, story_id)
    if info["task"] is None:
        raise BuildError(f"{story_id} has no open tasks")
    if not expedite and not is_ready(info["status"]):
        raise BuildError(f"{story_id} is '{info['status'] or 'unmarked'}', not build-ready; run 'agtoosa spec approve {story_id}' or pass --expedite")
    if not expedite:
        problem = approvals.spec_signature(root, story_id, path).problem
        if problem:
            raise BuildError(f"{problem}, or pass --expedite")
    from agtoosa.workflow import spec_quality
    held = spec_quality.open_blockers(path.read_text(encoding="utf-8"))
    if held:
        raise BuildError(f"{story_id} has an open decision: {held[0]}")
    argv = command_argv(test_command)
    if not argv:
        raise BuildError("a test command is required: a task is never done without a recorded result")
    if _git(root, "rev-parse", "--is-inside-work-tree").returncode != 0:
        raise BuildError("not a git repository")
    return path, info, argv


def complete_task(root: Path, story_id: str, test_command: str, expedite: bool = False,
                  timeout: int = 900) -> Dict[str, Any]:
    """Run the test; only on success tick the next task and commit it with the staged slice."""
    started = time.monotonic()
    path, info, argv = _may_complete(root, story_id, test_command, expedite)
    staged = [f for f in _git(root, "diff", "--cached", "--name-only").stdout.splitlines() if f]
    if not staged:
        raise BuildError("stage the files for this slice first (git add <files>)")
    sensitive = [f for f in staged if is_sensitive_filename(Path(f))]
    if sensitive:
        raise BuildError(f"refusing to commit sensitive file(s): {', '.join(sensitive)}")

    try:
        run = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BuildError(f"test command did not run: {type(exc).__name__}") from exc
    if run.returncode != 0:
        tail = redact_secrets("\n".join((run.stdout + run.stderr).strip().splitlines()[-15:]))
        raise BuildError(f"tests are red (exit {run.returncode}); nothing was ticked or committed\n{tail}")

    original = path.read_text(encoding="utf-8")
    command = redact_secrets(_line(test_command)).replace("`", "'")
    evidence = f"- {datetime.date.today().isoformat()} {info['task']}: `{command}` passed (exit 0)"
    text = tick_task(original, None, evidence)

    done = info["total"] - info["open"] + 1
    plan = root / "docs" / "Master-Plan.md"
    plan_original = plan.read_text(encoding="utf-8") if plan.is_file() else None
    path.write_text(text, encoding="utf-8")
    touched = [path]
    if plan_original is not None:
        updated = plan_progress(plan_original, story_id, done, info["total"])
        if updated != plan_original:
            plan.write_text(updated, encoding="utf-8")
            touched.append(plan)

    subject = f"{story_id}: {_line(info.get('description') or info['task'])}"[:72]
    added = _git(root, "add", "--", *[p.relative_to(root).as_posix() for p in touched])
    commit = _git(root, "commit", "-m", subject, "-m", f"Task: {info['task']}") if added.returncode == 0 else added
    if commit.returncode != 0:
        path.write_text(original, encoding="utf-8")
        if plan_original is not None:
            plan.write_text(plan_original, encoding="utf-8")
        _git(root, "add", "--", *[p.relative_to(root).as_posix() for p in touched])
        raise BuildError("git commit failed; the task was not ticked\n" + (commit.stderr or commit.stdout).strip()[-600:])
    sha = _git(root, "rev-parse", "--short", "HEAD").stdout.strip()
    try:
        duration = max(0.0, time.monotonic() - started)
    except Exception:
        duration = None
    run_metrics.record_task(
        root, story_id, info["task"], duration_seconds=duration, model_tokens=None,
        changed_files=staged, pack_files=None, commit=sha, source="build",
    )
    tail = "\n".join((run.stdout + run.stderr).strip().splitlines()[-5:])
    proven = _record_proof(root, story_id, info.get("description") or "", argv, command, tail)
    return {"story": story_id, "task": info["task"], "commit": sha, "done": done, "total": info["total"],
            "proven": proven}


def _changed_paths(root: Path, *args: str) -> List[str]:
    listing = _git(root, *args)
    if listing.returncode != 0:
        raise BuildError("could not read the changed files: " + (listing.stderr or "git failed").strip()[-200:])
    return [p for p in listing.stdout.split("\0") if p and not p.startswith(".agtoosa/")]


def _strict_review(root: Path, store: Any) -> None:
    """Refresh the graph and run the strict architecture review; any warning or error stops the task."""
    from agtoosa.parser import ParserEngine
    from agtoosa.review.intelligence import ReviewIntelligenceEngine
    from agtoosa.workflow import review_record
    try:
        ParserEngine().index_workspace(root, store)
    except Exception as exc:
        raise BuildError(f"the graph refresh failed ({type(exc).__name__}: {redact_secrets(str(exc))[:200]}); "
                         "nothing was ticked or committed") from exc
    report = ReviewIntelligenceEngine(store, root).review()
    review_record.record_review(store, root, report)
    if report.verdict != "APPROVED":
        problems = [f"  [{f.category}] {redact_secrets(f.message)}" for f in report.findings if f.severity != "INFO"]
        more = [f"  and {len(problems) - 10} more; see them with: agtoosa review --strict"] if len(problems) > 10 else []
        raise BuildError("\n".join([f"the architecture review is {report.verdict}; nothing was ticked or committed",
                                    *problems[:10], *more]))


def finish_task(root: Path, story_id: str, test_command: str, store: Any, expedite: bool = False) -> Dict[str, Any]:
    """Refresh the graph, review, test, stage the task's own files, then tick and commit (DEV-429).

    It stops at the first failure and leaves the spec, the plan and the staged files as they were. Dispatched and
    lane work has its own gate and does not come through here.
    """
    from agtoosa.workflow import plan_sync, review_record, spec_drift, work_packages
    path, info, _ = _may_complete(root, story_id, test_command, expedite)
    own = LEAVE_ALONE.sub("", info["description"])
    named = spec_drift.owner_patterns(f"## Tasks\n\n- {own}\n")
    bookkeeping = {path.relative_to(root).as_posix(), "docs/Master-Plan.md", "docs/plan/plan.json"}
    staged = _changed_paths(root, "diff", "--cached", "--no-renames", "--name-only", "-z")
    loose = sorted({*_changed_paths(root, "diff", "--relative", "--no-renames", "--name-only", "-z"),
                    *_changed_paths(root, "ls-files", "--others", "--exclude-standard", "-z")})
    mine = [p for p in loose if any(work_packages.owns(n, p) for n in named)]
    if not staged and not mine:
        raise BuildError("none of the files this task names has changed; stage the files for this slice first (git add <files>)")
    index = _git(root, "write-tree")
    if index.returncode != 0:
        raise BuildError("the staged files cannot be saved; finish the merge or rebase first")

    _strict_review(root, store)
    reviewed = review_record.index_digest(store, bookkeeping)
    try:
        if mine and _git(root, "add", "-A", "--", *(f":(literal){p}" for p in mine)).returncode != 0:
            raise BuildError("could not stage the task's files; nothing was ticked or committed")
        result = complete_task(root, story_id, test_command, expedite=expedite)
    except BaseException:
        _git(root, "read-tree", index.stdout.strip())
        _git(root, "update-index", "-q", "--refresh")
        raise
    plan_sync.sync_safely(root, "build")
    result["left_out"] = [p for p in loose if p not in mine and p not in bookkeeping]
    try:
        from agtoosa.parser import ParserEngine
        ParserEngine().index_workspace(root, store)
        result["review_current"] = review_record.carry_over(store, root, reviewed, bookkeeping)
    except Exception:  # the task is committed; the next step then asks for a new review
        result["review_current"] = False
    return result


def add_task(root: Path, title: str, kind: str = "chore", now: bool = False) -> Dict[str, Any]:
    """Capture a bug or chore found mid-build as one Master-Plan row, with no spec."""
    title = _line(title).replace("|", "/")
    if not title:
        raise BuildError("a task title is required")
    if kind not in TASK_TYPES:
        raise BuildError(f"type must be one of: {', '.join(TASK_TYPES)}")
    plan = root / "docs" / "Master-Plan.md"
    text = plan.read_text(encoding="utf-8") if plan.is_file() else "# Master Plan\n"
    number = max([int(n) for n in TASK_ID.findall(text)] or [0]) + 1
    task_id = f"TASK-{number:03d}"
    row = f"| {task_id} | {kind} | {title} | {'Now' if now else 'Queued'} | {datetime.date.today().isoformat()} |"
    marker = "## Tasks\n"
    if marker in text:
        start = text.index(marker)
        end = text.find("\n## ", start + len(marker))
        end = len(text) if end == -1 else end
        text = text[:start] + text[start:end].rstrip("\n") + "\n" + row + "\n" + text[end:]
    else:
        text = text.rstrip("\n") + f"\n\n## Tasks\n\n| Task | Type | Title | State | Captured |\n|---|---|---|---|---|\n{row}\n"
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text(text, encoding="utf-8")
    return {"task": task_id, "type": kind, "title": title, "state": "Now" if now else "Queued"}
