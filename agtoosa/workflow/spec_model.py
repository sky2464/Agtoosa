"""Read a spec file into data: acceptance criteria, tasks, work packages and verify commands."""

import re
from agtoosa.core import criteria as criterion_reader
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import spec_authoring as sa

AC = re.compile(r"^- (?:\[[ xX]\] )?\*{0,2}(AC-\d+)\*{0,2}[:\s]\s*(.+)$")
TASK = re.compile(r"^- \[([ xX])\] \*\*Task ([\w.]+)\*\*:\s*(.+)$")
WP = re.compile(r"^- \*\*(WP-[\w.-]+)\*\*:\s*(.+)$")
CMD = re.compile(r"`([^`]+)`")
CELLS = re.compile(r"(?<!\\)\|")
NO_VALUE = ("", "-", "—", "none", "n/a")
# Table headings a work-package column may have, and the package field each one fills.
COLUMNS = {"id": "id", "package": "id", "title": "title", "depends_on": "depends", "depends on": "depends",
           "depends": "depends", "owned_files": "files", "owned files": "files", "files": "files",
           "verification": "verification", "verify": "verification", "role": "role", "tier": "tier",
           "tasks": "tasks", "task": "tasks"}


def read(root: Path, story: str) -> Dict[str, Any]:
    path = sa.find_spec(root, story)
    text = path.read_text(encoding="utf-8")
    title = re.match(r"# (DEV-\d+[a-z]?): (.+)", text)
    status = re.search(r"\*\*Status:\*\*\s*(.+)", text)
    spec: Dict[str, Any] = {"story": story, "title": title.group(2).strip() if title else "", "status": status.group(1).strip() if status else "",
                            "path": path.relative_to(root).as_posix(), "acs": [], "tasks": [], "packages": [], "verify": []}
    section, header = "", []
    for line in text.splitlines():
        if line.startswith("## "):
            section, header = line[3:].strip().lower(), []
            continue
        if "work package" in section and line.startswith("|"):
            cells = _cells(line)
            if not header:
                header = [COLUMNS.get(c.lower().strip("`* "), "") for c in cells]
            elif not all(set(c) <= set(":-") for c in cells):
                spec["packages"].append(_row_package(header, cells))
            continue
        m = TASK.match(line)
        if m:
            spec["tasks"].append({"id": m.group(2), "text": m.group(3).strip(), "done": m.group(1).lower() == "x"})
        m = WP.match(line)
        if m and "work package" in section:
            spec["packages"].append(_package(m.group(1), m.group(2)))
        if "verify" in section and line.startswith("- "):
            spec["verify"] += CMD.findall(line)
    spec["acs"] = [{"id": key, "text": body} for key, body in criterion_reader.pairs(text)]
    return spec


def _package(pid: str, rest: str) -> Dict[str, Any]:
    parts = [p.strip() for p in rest.split("|")]
    pkg: Dict[str, Any] = {"id": pid, "title": parts[0], "files": [], "depends": []}
    for p in parts[1:]:
        key, _, val = p.partition(":")
        items = [x.strip() for x in val.split(",") if x.strip()]
        if key.strip().lower() == "files":
            pkg["files"] = items
        elif key.strip().lower() in ("depends", "depends on", "depends_on"):
            pkg["depends"] = items
        elif key.strip().lower() in ("tasks", "task"):
            pkg["tasks"] = items
        elif key.strip().lower() in ("verify", "verification"):
            pkg["verification"] = _commands(val)
        elif key.strip().lower() in ("role", "tier"):
            pkg[key.strip().lower()] = val.strip().lower()
    return pkg


def _cells(line: str) -> List[str]:
    """The cells of a table row; ``\\|`` stands for a pipe inside a cell."""
    row = line.strip()[1:]
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return [c.strip().replace("\\|", "|") for c in CELLS.split(row)]


def _commands(cell: str) -> List[str]:
    """The commands of a verification cell: each one in backticks, or the whole cell."""
    found = CMD.findall(cell)
    return found or ([cell.strip()] if cell.strip().lower() not in NO_VALUE else [])


def _row_package(header: List[str], cells: List[str]) -> Dict[str, Any]:
    """One row of the ``## Work Packages`` table (DEV-340), in the same shape as the bullet form."""
    pkg: Dict[str, Any] = {"id": "", "title": "", "files": [], "depends": []}
    for name, cell in zip(header, cells):
        if name == "verification":
            pkg[name] = _commands(cell)
        elif name in ("files", "depends", "tasks"):
            items = [x.strip().strip("`").strip() for x in cell.split(",")]
            pkg[name] = [x for x in items if x.lower() not in NO_VALUE]
        elif name:
            plain = cell.strip("`* ")
            pkg[name] = "" if plain.lower() in NO_VALUE else plain.lower() if name in ("role", "tier") else plain
    pkg["title"] = pkg["title"] or pkg["id"]
    return pkg
