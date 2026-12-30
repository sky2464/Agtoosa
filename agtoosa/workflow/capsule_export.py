"""Render a handoff capsule for the agent that will do the work (DEV-336). The JSON capsule stays the only format."""

import json
import re
from typing import Any, Callable, Dict

from agtoosa.core.untrusted import sanitize

TEXT_LIMIT = 2000


def as_json(capsule: Dict[str, Any]) -> str:
    return json.dumps(capsule, indent=2, sort_keys=True) + "\n"


def _fenced(text: str) -> str:
    """A code block whose fence is longer than any run of backticks inside it."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}json\n{text.rstrip()}\n{fence}"


def as_markdown(capsule: Dict[str, Any]) -> str:
    """Work order for a person or an agent, with the exact capsule and a result to fill in at the end."""
    result = {"capsule_id": capsule["capsule_id"], "changed_files": [],
              "evidence": [{"ac": a["id"], "proof": ""} for a in capsule["acceptance"]],
              "commands": [{"cmd": c, "exit_code": None} for c in capsule["verify"]]}
    budget = capsule["budget"]
    parts = [
        f"# {capsule['story']}: {sanitize(capsule['title'], 200)}",
        f"Capsule `{capsule['capsule_id']}`. Change only the owned files, at most {budget['max_files']} of them, in at most "
        f"{budget['max_minutes']} minutes.",
        "## Acceptance criteria\n\n" + "\n".join(f"- **{a['id']}**: {sanitize(a['text'], TEXT_LIMIT)}" for a in capsule["acceptance"]),
        "## Open tasks\n\n" + ("\n".join(f"- **{t['id']}**: {sanitize(t['text'], TEXT_LIMIT)}" for t in capsule["tasks"]) or "- none"),
        "## Owned files\n\n" + "\n".join(f"- {sanitize(f, 300)}" for f in capsule["owned_files"]),
        "## Commands that must pass\n\n" + "\n".join(f"- {sanitize(c, 300)}" for c in capsule["verify"]),
        f"## Result to return\n\nSave this as JSON and run `agtoosa capsule return {capsule['story']} RESULT.json`.\n\n"
        + _fenced(json.dumps(result, indent=2)),
        "## Capsule\n\n" + _fenced(as_json(capsule)),
    ]
    return "\n\n".join(parts) + "\n"


EXPORTERS: Dict[str, Callable[[Dict[str, Any]], str]] = {"json": as_json, "markdown": as_markdown}
SUFFIXES = {"json": ".json", "markdown": ".md"}
