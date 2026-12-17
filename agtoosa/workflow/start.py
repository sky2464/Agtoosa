"""Calm conversational start (DEV-180): say hi, pick a project, then work. One question at a time, at most two next steps (see docs/voice.md)."""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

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
