"""Lean token budget: a light first start and a lean context per slice (DEV-181). Token counts are estimates (chars / 4)."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import spec_model as sm

CONFIG = Path(".agtoosa") / "budget.json"
DEFAULTS = {"first_start": 1500, "slice": 6000}
MAX_FILE = 400_000


def tokens(text: str) -> int:
    return (len(text) + 3) // 4


def budgets(root: Path) -> Dict[str, int]:
    p = root / CONFIG
    try:
        user = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError:
        user = {}
    return {k: int(user.get(k, v)) for k, v in DEFAULTS.items()}


def _fit(text: str, room: int) -> str:
    if tokens(text) <= room:
        return text
    return text[: max(room, 0) * 4].rstrip() + "\n… [cut to fit the budget]\n"


def first_start(root: Path) -> Dict[str, Any]:
    """Charter heading and the next step only. Everything else is loaded when asked for."""
    limit = budgets(root)["first_start"]
    parts: List[str] = []
    plan = root / "docs" / "Master-Plan.md"
    if plan.is_file():
        head = plan.read_text(encoding="utf-8", errors="replace").split("\n## ", 1)[0]
        parts.append(_fit(head, limit // 2))
    text = "\n".join(parts) or "No Master-Plan yet; run `agtoosa init`."
    return {"text": _fit(text, limit), "tokens": tokens(text), "budget": limit}


_PATH = re.compile(r"`([\w./-]+\.[\w]+)`")


def slice_context(root: Path, story: str, files: List[str] = None) -> Dict[str, Any]:
    """The criteria, open tasks and only the files the slice names, cut to the budget. Reports what was left out."""
    limit = budgets(root)["slice"]
    spec = sm.read(root, story)
    head = f"# {story}: {spec['title']}\n\n## Acceptance criteria\n" + "\n".join(f"- {a['id']}: {a['text']}" for a in spec["acs"]) + "\n\n## Open tasks\n"
    head += "\n".join(f"- {t['id']}: {t['text']}" for t in spec["tasks"] if not t["done"]) + "\n"
    wanted = list(files or sorted({f for p in spec["packages"] for f in p["files"] if "*" not in f}))
    if not wanted:
        wanted = sorted({m for t in spec["tasks"] if not t["done"] for m in _PATH.findall(t["text"])})
    used, out, left_out = tokens(head), [head], []
    for rel in wanted:
        p = root / rel
        if ".." in Path(rel).parts or not p.is_file() or p.stat().st_size > MAX_FILE:
            left_out.append(rel)
            continue
        body = p.read_text(encoding="utf-8", errors="replace")
        room = limit - used
        if room < 50:
            left_out.append(rel)
            continue
        block = f"\n## {rel}\n```\n{_fit(body, room - 20)}\n```\n"
        out.append(block)
        used += tokens(block)
    text = "".join(out) + (("\n_Left out to stay within budget: " + ", ".join(left_out) + "_\n") if left_out else "")
    return {"text": text, "tokens": tokens(text), "budget": limit, "left_out": left_out}
