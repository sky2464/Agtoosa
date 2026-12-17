"""Adaptive experience level: how much explanation a reply carries (DEV-221). Local counts only."""

import json
import os
from pathlib import Path
from typing import Any, Dict, List

PROFILE = Path(".agtoosa") / "profile.json"
LEVELS = ("beginner", "standard", "expert")


class ExperienceError(ValueError):
    pass


def load(root: Path) -> Dict[str, Any]:
    p = root / PROFILE
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError:
        data = {}
    data.setdefault("level", "standard")
    data.setdefault("auto", True)
    data.setdefault("uses", {})
    return data


def _save(root: Path, data: Dict[str, Any]) -> None:
    p = root / PROFILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def suggest(uses: Dict[str, int]) -> str:
    total, distinct = sum(uses.values()), len(uses)
    if total < 15:
        return "beginner"
    if total >= 60 and distinct >= 12:
        return "expert"
    return "standard"


def record_use(root: Path, command: str) -> str:
    """Count a command. In auto mode the level follows the counts; an explicit choice is never overridden."""
    data = load(root)
    data["uses"][command] = data["uses"].get(command, 0) + 1
    if data["auto"]:
        data["level"] = suggest(data["uses"])
    _save(root, data)
    return data["level"]


def set_level(root: Path, level: str) -> None:
    if level not in LEVELS and level != "auto":
        raise ExperienceError(f"level must be one of {', '.join(LEVELS)} or auto")
    data = load(root)
    if level == "auto":
        data["auto"], data["level"] = True, suggest(data["uses"])
    else:
        data["auto"], data["level"] = False, level
    _save(root, data)


def shape(level: str, summary: str, explanation: str, next_steps: List[str]) -> str:
    """Same facts at every level; only the amount of teaching changes. Always at most two next steps."""
    steps = next_steps[:2]
    if level == "beginner":
        return "\n".join([summary, "", explanation, "", "Next: " + (steps[0] if steps else "nothing, you are done")])
    if level == "expert":
        return summary + ("\n→ " + "; ".join(steps) if steps else "")
    return "\n".join([summary] + [f"→ {s}" for s in steps])
