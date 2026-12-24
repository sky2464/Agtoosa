"""Read open work from a Master-Plan in the pre-graph AgToosa layout (v0.3.x).

That layout lists stories in ``## Active Cycle`` and ``## Backlog`` tables and keeps specs in ``Docs/archived``.
These rows are shown so existing work is not reported as "no stories yet"; ``agtoosa migrate legacy`` moves the project
to the current layout.
"""

import re
from pathlib import Path
from typing import Dict, List

SECTIONS = ("active cycle", "backlog")
PLAN_STORY = re.compile(r"^\**(DEV-\d+[a-z]?)\**$")
PROGRESS = re.compile(r"^(\d+)\s*/\s*(\d+)$")


def has_old_layout(root: Path) -> bool:
    """True when the framework files of the older layout are still in the docs folder."""
    return any(any((root / name).glob("AgToosa_*.md")) for name in ("docs", "Docs"))


def _row_cells(line: str) -> List[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def old_plan_rows(root: Path) -> List[Dict[str, object]]:
    """Story rows in file order. Rows that are incomplete or are not stories are skipped."""
    plan = next((p for p in (root / "docs" / "Master-Plan.md", root / "Docs" / "Master-Plan.md") if p.is_file()), None)
    if plan is None:
        return []
    rows: List[Dict[str, object]] = []
    section, header = "", []
    for line in plan.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## "):
            section, header = line[3:].strip(), []
            continue
        if section.lower() not in SECTIONS:
            continue
        if not line.lstrip().startswith("|"):
            header = []
            continue
        cells = _row_cells(line)
        if not header:
            header = [c.lower() for c in cells]
            continue
        if "id" not in header or "status" not in header or len(cells) != len(header):
            continue
        row = dict(zip(header, cells))
        story = PLAN_STORY.match(row["id"])
        if not story:
            continue
        progress = PROGRESS.match(row.get("tasks done", ""))
        rows.append({"id": story.group(1), "title": row.get("title", ""), "status": row["status"], "section": section,
                     "done": int(progress.group(1)) if progress else 0,
                     "total": int(progress.group(2)) if progress else 0})
    return rows
