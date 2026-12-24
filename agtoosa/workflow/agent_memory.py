"""Agent identity layers and memory curation (DEV-252).

Each role agent has three layers under ``.agtoosa/agents/<role>/`` with different change rights:

* ``soul.md``     values; only a person at an interactive terminal may change it
* ``persona.md``  the role; only a person (the lead) may change it
* ``memory.md``   what the agent learns; the agent may append, curation is proposal-only

Curation is offline and never applies by itself: it writes a proposed file and a diff, and applying needs a person.
Detection is lexical (same subject, opposite polarity, or the same key with different values); it will not understand paraphrase.
"""

import datetime
import difflib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.core import safe_write
from agtoosa.security import approvals

LAYERS = ("soul", "persona", "memory")
HUMAN_ONLY = ("soul", "persona")
ROOT = Path(".agtoosa") / "agents"
ROLE = re.compile(r"^[a-z][a-z0-9-]{0,40}$")
DATE = re.compile(r"\[(\d{4}-\d{2}-\d{2})\]")
MAX_MEMORY_BYTES = 8 * 1024
MAX_PROJECT_FILE_BYTES = 24 * 1024
STALE_DAYS = 180


class MemoryError_(ValueError):
    pass


def layer_path(root: Path, role: str, layer: str) -> Path:
    if not ROLE.match(role):
        raise MemoryError_("role must be lowercase letters, digits and dashes")
    if layer not in LAYERS:
        raise MemoryError_(f"layer must be one of {', '.join(LAYERS)}")
    return root / ROOT / role / f"{layer}.md"


def can_write(layer: str, identity: str) -> bool:
    return identity == approvals.HUMAN if layer in HUMAN_ONLY else True


def write_layer(root: Path, role: str, layer: str, text: str, append: bool = False) -> Path:
    path = layer_path(root, role, layer)
    who = approvals.caller_identity()
    if not can_write(layer, who):
        raise MemoryError_(f"the {layer} layer can only be changed by a person at an interactive terminal (caller is '{who}')")
    if append and layer == "memory":
        text = stamp(text)
    if append and path.is_file():
        text = path.read_text(encoding="utf-8").rstrip("\n") + "\n" + text.strip("\n") + "\n"
    safe_write.write(path, text.rstrip("\n") + "\n", root=root, label=f"agent {layer}")
    return path


def stamp(text: str, today: Optional[datetime.date] = None) -> str:
    """Date each new entry that has no date, so curation can tell when it goes stale (DEV-304).

    Bulleted text dates its bullets; text with no bullet turns each line (headings aside) into a dated one.
    """
    mark = f"[{(today or datetime.date.today()).isoformat()}]"
    lines = text.strip("\n").split("\n")
    bulleted = any(ln.strip().startswith(("- ", "* ")) for ln in lines)
    out = []
    for line in lines:
        body = line.strip()
        if not body or body.startswith("#") or DATE.search(body) or (bulleted and not body.startswith(("- ", "* "))):
            out.append(line)
        else:
            out.append(f"{line.rstrip() if bulleted else '- ' + body} {mark}")
    return "\n".join(out)


# ---- parsing and detection ------------------------------------------------------------------------

def entries(text: str) -> List[Tuple[int, str]]:
    return [(n, ln.strip()[2:].strip()) for n, ln in enumerate(text.split("\n"), 1) if ln.strip().startswith(("- ", "* ")) and ln.strip()[2:].strip()]


def _norm(s: str) -> str:
    return " ".join(re.sub(r"\[\d{4}-\d{2}-\d{2}\]", "", s).lower().replace("don't", "do not").replace("never", "not").split()).strip(" .")


def _polarity(s: str) -> Tuple[bool, str]:
    n = _norm(s)
    neg = bool(re.search(r"\b(do not|must not|should not|cannot|can not|not|avoid|no longer)\b", n))
    core = re.sub(r"\b(always|do not|must not|should not|cannot|can not|not|avoid|no longer|never|use|prefer|must|should)\b", "", n)
    return neg, " ".join(core.split())


def find_duplicates(items: List[Tuple[int, str]]) -> List[Dict[str, Any]]:
    seen: Dict[str, Tuple[int, str]] = {}
    out = []
    for n, t in items:
        k = _norm(t)
        if k in seen:
            out.append({"kind": "duplicate", "lines": [seen[k][0], n], "text": t})
        else:
            seen[k] = (n, t)
    return out


def find_conflicts(items: List[Tuple[int, str]]) -> List[Dict[str, Any]]:
    out = []
    for i, (n1, t1) in enumerate(items):
        neg1, core1 = _polarity(t1)
        kv1 = re.match(r"^([\w .-]{2,40}?):\s*(.+)$", t1)
        for n2, t2 in items[i + 1:]:
            neg2, core2 = _polarity(t2)
            if core1 and core1 == core2 and neg1 != neg2:
                out.append({"kind": "conflict", "lines": [n1, n2], "text": f"'{t1}' vs '{t2}'"})
                continue
            kv2 = re.match(r"^([\w .-]{2,40}?):\s*(.+)$", t2)
            if kv1 and kv2 and _norm(kv1.group(1)) == _norm(kv2.group(1)) and _norm(kv1.group(2)) != _norm(kv2.group(2)):
                out.append({"kind": "conflict", "lines": [n1, n2], "text": f"'{kv1.group(1)}' has two values: '{kv1.group(2)}' and '{kv2.group(2)}'"})
    return out


def find_stale(items: List[Tuple[int, str]], today: Optional[datetime.date] = None, days: int = STALE_DAYS) -> List[Dict[str, Any]]:
    today = today or datetime.date.today()
    out = []
    for n, t in items:
        m = DATE.search(t)
        if m and (today - datetime.date.fromisoformat(m.group(1))).days > days:
            out.append({"kind": "stale", "lines": [n], "text": t})
    return out


def lint(text: str, name: str, max_bytes: int, today: Optional[datetime.date] = None) -> List[Dict[str, Any]]:
    items = entries(text)
    problems = find_duplicates(items) + find_conflicts(items) + find_stale(items, today)
    size = len(text.encode("utf-8"))
    if size > max_bytes:
        problems.append({"kind": "size", "lines": [], "text": f"{name} is {size} bytes (limit {max_bytes}); curate or split it"})
    return problems


# ---- curation (proposal only) ---------------------------------------------------------------------

def propose(text: str, today: Optional[datetime.date] = None, days: int = STALE_DAYS) -> Dict[str, Any]:
    """Proposed text with duplicates and stale entries removed. Conflicts are reported, never auto-resolved."""
    items = entries(text)
    drop = {ln for p in find_duplicates(items) for ln in p["lines"][1:]} | {ln for p in find_stale(items, today, days) for ln in p["lines"]}
    kept = [ln for n, ln in enumerate(text.split("\n"), 1) if n not in drop]
    proposed = "\n".join(kept)
    diff = "".join(difflib.unified_diff(text.splitlines(True), (proposed + "\n").splitlines(True), "memory.md", "memory.proposed.md"))
    return {"proposed": proposed if proposed.endswith("\n") else proposed + "\n", "diff": diff, "removed_lines": sorted(drop),
            "conflicts": find_conflicts(items)}


def write_proposal(root: Path, role: str, today: Optional[datetime.date] = None) -> Dict[str, Any]:
    src = layer_path(root, role, "memory")
    if not src.is_file():
        raise MemoryError_(f"{role} has no memory layer yet")
    res = propose(src.read_text(encoding="utf-8"), today)
    base = src.parent
    (base / "memory.proposed.md").write_text(res["proposed"], encoding="utf-8")
    (base / "memory.proposal.diff").write_text(res["diff"], encoding="utf-8")
    return res


def apply_proposal(root: Path, role: str) -> Dict[str, Any]:
    who = approvals.caller_identity()
    if who != approvals.HUMAN:
        raise MemoryError_(f"applying a curation proposal needs a person at an interactive terminal (caller is '{who}')")
    src = layer_path(root, role, "memory")
    prop = src.parent / "memory.proposed.md"
    if not prop.is_file():
        raise MemoryError_("no proposal to apply; run curate first")
    safe_write.write(src, prop.read_text(encoding="utf-8"), root=root, label="memory curate")
    prop.unlink()
    (src.parent / "memory.proposal.diff").unlink(missing_ok=True)
    return {"role": role, "applied": True}
