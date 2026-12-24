"""Calm conversational start (DEV-180): say hi, pick a project, then work. One question at a time, at most two next steps (see docs/voice.md)."""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.workflow import decision_step as ds
from agtoosa.workflow import experience as xp

REGISTRY = Path(".agtoosa") / "projects.json"


def projects(home: Path) -> Dict[str, str]:
    p = home / REGISTRY
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError:
        data = {}
    return {k: v for k, v in sorted(data.items()) if isinstance(v, str)}


def remember(home: Path, name: str, path: Path) -> None:
    data = projects(home)
    data[name] = str(path.resolve())
    p = home / REGISTRY
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def hello(root: Path, home: Path, pick: Optional[str] = None) -> Dict[str, Any]:
    """Light by design: no graph build, no file scan. Reads the spec folder and the experience profile only."""
    level = xp.load(root)["level"]
    known = projects(home)
    here = root.name
    if pick is not None:
        target = known.get(pick) or (pick if pick.isdigit() and int(pick) <= len(known) and list(known.values())[int(pick) - 1] else None)
        if target is None:
            return {"greeting": "I don't know that project yet.", "question": "Which project would you like to work on?", "projects": sorted(known), "next_steps": []}
        root = Path(target)
        here = root.name
    greeting = {"beginner": f"Hi! You're in {here}. I'll keep this simple and guide you.", "standard": f"Hi, you're in {here}.", "expert": f"{here}."}[level]
    d = ds.next_decision(root) if (root / "docs" / "specs").is_dir() else {"kind": "none", "question": "", "options": []}
    steps: List[str] = []
    if d["kind"] == "question":
        steps.append(d["question"])
    elif d["kind"] == "step":
        steps.append(d["options"][0]["consequence"])
    else:
        steps.append("Describe what you want to build and I'll draft a spec: `agtoosa spec new`.")
    if len(known) > 1 and pick is None:
        steps.append("Switch project with `agtoosa hello --pick NAME`.")
    return {"greeting": greeting, "question": "", "projects": sorted(known), "next_steps": steps[:2], "level": level}


# The plain first screen: one state line and at most two next steps (DEV-290).
MAX_LINE = 160


def one_line(text: Any, limit: int = MAX_LINE) -> str:
    """Project text made safe for one terminal line: printable, single line, bounded."""
    cleaned = "".join(ch if ch.isprintable() else " " for ch in str(text or ""))
    cleaned = " ".join(cleaned.split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1].rstrip() + "…"


def advised_command(snapshot: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """The one advanced command a finding calls for, or None when nothing needs one."""
    graph = snapshot.get("graph") or {}
    if not graph.get("built"):
        return "The code graph is not built yet.", "agtoosa graph build"
    if (graph.get("review") or {}).get("verdict") not in (None, "", "APPROVED"):
        return "The last architecture review found problems.", "agtoosa review"
    queue = (snapshot.get("runs") or {}).get("queue") or {}
    if queue.get("paused"):
        return "The agent run queue is paused.", "agtoosa queue status"
    return None


def next_steps(snapshot: Dict[str, Any]) -> List[str]:
    """At most two runnable commands: the next step, then the advanced command a finding needs."""
    decision = snapshot.get("next") or {}
    steps: List[str] = []
    if decision.get("command"):
        steps.append(" ".join(decision["command"]))
    elif decision.get("story"):
        steps.append("agtoosa next")
    finding = advised_command(snapshot)
    if finding and finding[1] not in steps:
        steps.append(finding[1])
    return steps[:2]


def state_line(snapshot: Dict[str, Any]) -> str:
    decision = snapshot.get("next") or {}
    story = f" · {decision['story']} {decision.get('title') or ''}" if decision.get("story") else ""
    return one_line(f"{str(decision.get('phase') or 'idle').upper()}{story}: {decision.get('reason') or ''}")
