"""Ideas kept for later, apart from committed work (DEV-417).

An idea gets its own stable id, never a DEV number, a version or a task. It lives between two markers in the
Master-Plan, or in local notes while there is no plan; text outside the markers is never rewritten.
"""

import datetime
import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import safe_write
from agtoosa.core.security import redact_secrets

PLAN = Path("docs") / "Master-Plan.md"
NOTES = Path(".agtoosa") / "ideas.md"
START, END = "<!-- AGTOOSA_IDEAS_START -->", "<!-- AGTOOSA_IDEAS_END -->"
STATES = ("proposed", "deferred", "rejected", "promoted")
LINE = re.compile(r"^- (IDEA-[0-9a-f]{8}) \[(\w+)\] (.*?)(?: \((.*)\))?$")
FILLER = re.compile(r"\b(?:please|save|note|record|capture|park|remember|add|put|keep|this|that|for later|later|someday|"
                    r"(?:to|on|in) (?:the |our |my )?(?:backlog|roadmap|idea list|ideas|master ?plan)|the|a|an)\b")


class IdeaError(ValueError):
    pass


def _clean(text: str) -> str:
    return redact_secrets(" ".join(str(text or "").split())).replace("<!--", "").replace("-->", "").replace("(", "[").replace(")", "]")[:200]


def idea_id(text: str) -> str:
    """The same idea in other words of saving it gets the same id."""
    words = re.sub(r"[^a-z0-9 ]+", " ", FILLER.sub(" ", " ".join(text.lower().split())))
    return "IDEA-" + hashlib.sha256(" ".join(words.split()).encode("utf-8")).hexdigest()[:8]


def _file(root: Path) -> Path:
    return root / PLAN if (root / PLAN).is_file() else root / NOTES


def _split(text: str) -> tuple:
    if START not in text or END not in text or text.index(END) < text.index(START):
        return None
    head, rest = text.split(START, 1)
    body, tail = rest.split(END, 1)
    return head, body, tail


def listing(root: Path) -> List[Dict[str, str]]:
    found: Dict[str, Dict[str, str]] = {}
    for path in (root / NOTES, root / PLAN):
        parts = _split(path.read_text(encoding="utf-8")) if path.is_file() else None
        for line in parts[1].splitlines() if parts else []:
            match = LINE.match(line.strip())
            if match:
                found[match[1]] = {"id": match[1], "state": match[2], "text": match[3], "note": match[4] or ""}
    return list(found.values())


def _put(root: Path, item: Dict[str, str]) -> None:
    """Rewrite only the managed lines, from the file as it is right now, so manual edits elsewhere survive."""
    path = _file(root)
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    parts = _split(text)
    if parts is None:
        if START in text or END in text:
            raise IdeaError(f"{path.name}: the ideas markers are damaged; fix them first")
        parts = (text.rstrip("\n") + "\n\n## Ideas\n\n" if text else "## Ideas\n\n", "\n", "\n")
    head, body, tail = parts
    line = f"- {item['id']} [{item['state']}] {item['text']}" + (f" ({item['note']})" if item["note"] else "")
    lines = [ln for ln in body.strip("\n").splitlines() if ln]
    index = next((i for i, ln in enumerate(lines) if ln.startswith(f"- {item['id']} ")), None)
    lines = lines + [line] if index is None else lines[:index] + [line] + lines[index + 1:]
    new = f"{head}{START}\n" + "\n".join(lines) + f"\n{END}{tail}"
    safe_write.write(path, safe_write.same_newlines(path, new), root=root, label="idea")


def capture(root: Path, text: str, source: str = "conversation") -> Dict[str, Any]:
    """Record one proposed idea. Saving it again changes nothing."""
    text = _clean(text)
    if not text:
        raise IdeaError("there is nothing to save")
    ident = idea_id(text)
    for item in listing(root):
        if item["id"] == ident:
            return {**item, "created": False}
    item = {"id": ident, "state": "proposed", "text": text, "note": f"{_clean(source)}, {datetime.date.today().isoformat()}"}
    _put(root, item)
    return {**item, "created": True}


def decide(root: Path, ident: str, state: str, reason: str = "") -> Dict[str, Any]:
    """Record a clear decision. Promotion only marks the idea: planning, with its interview, still comes next."""
    if state not in STATES:
        raise IdeaError(f"state must be one of: {', '.join(STATES)}")
    item: Optional[Dict[str, str]] = next((i for i in listing(root) if i["id"] == ident), None)
    if item is None:
        raise IdeaError(f"no idea {ident}")
    history = f"{item['note']}; was {item['state']}" + (f": {_clean(reason)}" if reason else "")
    item = {**item, "state": state, "note": history[:300]}
    _put(root, item)
    return {**item, "next": "plan it with the interview" if state == "promoted" else ""}
