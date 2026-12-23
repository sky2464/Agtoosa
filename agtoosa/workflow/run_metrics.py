"""Local task measurements: duration, model tokens, changed files and pack hit share (DEV-289).

Each finished task appends one JSON line under ``.agtoosa/metrics/runs.jsonl`` with the story,
task, time, commit id, counts and workspace-relative paths only. A value that cannot be read is
stored as ``None`` (JSON null, shown as unknown), never as zero.

The same records feed the context re-ranker through :func:`feedback`.
"""

import datetime
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

STORE = Path(".agtoosa") / "metrics" / "runs.jsonl"
CITATION = re.compile(r"\[src:\s*([^\s:\]]+)")


def _number(value: Any, kind: type) -> Optional[Any]:
    if value is None or isinstance(value, bool):
        return None
    try:
        return kind(value)
    except (TypeError, ValueError):
        return None


def _paths(values: Any) -> Optional[List[str]]:
    if values is None or isinstance(values, (str, bytes)):
        return None
    try:
        return sorted(dict.fromkeys(str(v).replace("\\", "/") for v in values))
    except TypeError:
        return None


def pack_files_from_pack(pack: Optional[str]) -> Optional[List[str]]:
    """Workspace-relative files cited in a context pack, or None when no pack was read."""
    if pack is None:
        return None
    return sorted(set(CITATION.findall(str(pack))))


def pack_hit_share(changed_files: Optional[List[str]], pack_files: Optional[List[str]]) -> Optional[float]:
    """Share of changed files that were in the pack; unknown when either side is unreadable."""
    if changed_files is None or pack_files is None or not changed_files:
        return None
    changed = set(changed_files)
    return round(len(changed & set(pack_files)) / len(changed), 4)


def record_task(root: Path, story: str, task: str, *, duration_seconds: Any = None,
                model_tokens: Any = None, changed_files: Any = None, pack_files: Any = None,
                commit: Optional[str] = None, read_after: Any = None, edited_outside: Any = None,
                source: str = "", now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """Append one measurement record for a finished task and return it."""
    root = Path(root)
    changed = _paths(changed_files)
    pack = _paths(pack_files)
    outside = _paths(edited_outside)
    if outside is None and changed is not None and pack is not None:
        outside = sorted(set(changed) - set(pack))
    timestamp = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(datetime.timezone.utc)
    record = {
        "story": str(story),
        "task": str(task),
        "at": timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": str(commit) if commit else None,
        "source": source or None,
        "duration_seconds": _number(duration_seconds, float),
        "model_tokens": _number(model_tokens, int),
        "changed_files": changed,
        "pack_files": pack,
        "pack_hit_share": pack_hit_share(changed, pack),
        "read_after": _paths(read_after),
        "edited_outside": outside,
    }
    path = root / STORE
    path.parent.mkdir(parents=True, exist_ok=True)
    ignore = path.parent / ".gitignore"
    if not ignore.exists():  # local measurements must never dirty the user's tree
        ignore.write_text("*\n", encoding="utf-8")
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return record


def load(root: Path) -> List[Dict[str, Any]]:
    """All readable measurement records; damaged lines are skipped."""
    path = Path(root) / STORE
    if not path.is_file():
        return []
    out: List[Dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def feedback(root: Path) -> List[Dict[str, List[str]]]:
    """Records shaped for ``rerank_by_feedback``: read_after and edited_outside lists only."""
    out = []
    for row in load(root):
        read_after = row.get("read_after") if isinstance(row.get("read_after"), list) else []
        edited_outside = row.get("edited_outside") if isinstance(row.get("edited_outside"), list) else []
        out.append({"read_after": list(read_after), "edited_outside": list(edited_outside)})
    return out


def display(value: Any, suffix: str = "") -> str:
    """A measured value or the word unknown; never a zero substituted for missing data."""
    if value is None:
        return "unknown"
    if isinstance(value, float):
        return f"{round(value * 100, 1)}%" if suffix == "%" else f"{value:g}{suffix}"
    return f"{value}{suffix}"


MIN_TASKS_FOR_PROPOSAL = 10
IGNORED_FILE = Path(".agtoosa") / "metrics" / "budget-ignored.json"


class BudgetProposalError(ValueError):
    pass


def _mean(values: List[float]) -> Optional[float]:
    return round(sum(values) / len(values), 4) if values else None


def status_report(root: Path) -> Dict[str, Any]:
    """Per-task measurements and the summary shown by ``agtoosa status``, with sample sizes."""
    records = load(root)
    tokens = [r["model_tokens"] for r in records if isinstance(r.get("model_tokens"), int)
              and not isinstance(r.get("model_tokens"), bool)]
    hits = [r["pack_hit_share"] for r in records if isinstance(r.get("pack_hit_share"), (int, float))
            and not isinstance(r.get("pack_hit_share"), bool)]
    from agtoosa.workflow import lean_budget
    return {
        "tasks": [{"story": r.get("story"), "task": r.get("task"), "at": r.get("at"),
                   "duration_seconds": r.get("duration_seconds"), "model_tokens": r.get("model_tokens"),
                   "pack_hit_share": r.get("pack_hit_share"), "changed_files": r.get("changed_files")}
                  for r in records],
        "summary": {
            "task_count": len(records),
            "model_tokens": {"mean": round(sum(tokens) / len(tokens), 1) if tokens else None, "tasks": len(tokens)},
            "pack_hit_share": {"mean": _mean(hits), "tasks": len(hits)},
        },
        "budget": {"slice": lean_budget.budgets(root)["slice"]},
        "proposal": budget_proposal(root),
    }


def _fingerprint(proposal: Dict[str, Any]) -> str:
    return f"{proposal.get('current_tokens')}:{proposal.get('proposed_tokens')}:{proposal.get('tasks_with_hit_share')}:{proposal.get('mean_pack_hit_share')}"


def _ignored(root: Path) -> Optional[str]:
    path = Path(root) / IGNORED_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data.get("fingerprint") if isinstance(data, dict) else None


def budget_proposal(root: Path) -> Optional[Dict[str, Any]]:
    """A slice-budget proposal after at least 10 finished tasks, or None."""
    root = Path(root)
    records = load(root)
    if len(records) < MIN_TASKS_FOR_PROPOSAL:
        return None
    hits = [r["pack_hit_share"] for r in records if isinstance(r.get("pack_hit_share"), (int, float))
            and not isinstance(r.get("pack_hit_share"), bool)]
    if not hits:
        return None
    from agtoosa.workflow import lean_budget
    current = lean_budget.budgets(root)["slice"]
    mean_hit = round(sum(hits) / len(hits), 4)
    if mean_hit < 0.6:
        proposed = max(current + 500, int(round(current * 1.5)))
        reason = f"pack hit share {mean_hit:.0%} is below 60% over {len(hits)} task(s); a larger slice may include more needed files"
    else:
        proposed = max(500, int(round(current * 0.75)))
        if proposed >= current:
            proposed = max(500, current - 250)
        if proposed == current:
            return None
        reason = f"pack hit share {mean_hit:.0%} over {len(hits)} task(s); a smaller slice may be enough"
    proposal = {
        "current_tokens": current,
        "proposed_tokens": proposed,
        "mean_pack_hit_share": mean_hit,
        "tasks": len(records),
        "tasks_with_hit_share": len(hits),
        "reason": reason,
    }
    if _ignored(root) == _fingerprint(proposal):
        return None
    return proposal


def accept_budget_proposal(root: Path) -> Dict[str, Any]:
    """Apply the pending slice-budget proposal; only an explicit acceptance changes the budget."""
    root = Path(root)
    proposal = budget_proposal(root)
    if proposal is None:
        raise BudgetProposalError("no budget proposal to accept (need at least 10 finished tasks with a measured hit share)")
    from agtoosa.workflow import lean_budget
    path = root / lean_budget.CONFIG
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data["slice"] = proposal["proposed_tokens"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"accepted": True, "proposal": proposal, "path": lean_budget.CONFIG.as_posix(),
            "slice_tokens": proposal["proposed_tokens"]}


def ignore_budget_proposal(root: Path) -> Dict[str, Any]:
    """Dismiss the current proposal without changing the budget."""
    root = Path(root)
    proposal = budget_proposal(root)
    if proposal is None:
        raise BudgetProposalError("no budget proposal to ignore")
    path = root / IGNORED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"fingerprint": _fingerprint(proposal), "proposal": proposal}, indent=2) + "\n",
                    encoding="utf-8")
    return {"ignored": True, "proposal": proposal, "path": IGNORED_FILE.as_posix()}


def render_status(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    hits = summary["pack_hit_share"]
    tokens = summary["model_tokens"]
    lines = [f"📈 Finished task measurements ({summary['task_count']} tasks)",
             f"   • Pack hit share: {display(hits['mean'], '%')} per task ({hits['tasks']} tasks)",
             f"   • Model tokens:   {display(tokens['mean'])} per task ({tokens['tasks']} tasks)"]
    proposal = report.get("proposal")
    if proposal:
        lines += ["   • Budget proposal: slice "
                  f"{proposal['current_tokens']} -> {proposal['proposed_tokens']} tokens "
                  f"({proposal['reason']})",
                  "     accept: agtoosa status --accept-budget",
                  "     ignore: agtoosa status --ignore-budget"]
    return "\n".join(lines)
