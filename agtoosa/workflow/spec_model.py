"""Read a spec file into data: acceptance criteria, tasks, work packages and verify commands."""

import re
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import spec_authoring as sa

AC = re.compile(r"^- (?:\[[ xX]\] )?\*{0,2}(AC-\d+)\*{0,2}[:\s]\s*(.+)$")
TASK = re.compile(r"^- \[([ xX])\] \*\*Task ([\w.]+)\*\*:\s*(.+)$")
WP = re.compile(r"^- \*\*(WP-[\w.-]+)\*\*:\s*(.+)$")
CMD = re.compile(r"`([^`]+)`")


def read(root: Path, story: str) -> Dict[str, Any]:
    path = sa.find_spec(root, story)
    text = path.read_text(encoding="utf-8")
    title = re.match(r"# (DEV-\d+): (.+)", text)
    status = re.search(r"\*\*Status:\*\*\s*(.+)", text)
    spec: Dict[str, Any] = {"story": story, "title": title.group(2).strip() if title else "", "status": status.group(1).strip() if status else "",
                            "path": path.relative_to(root).as_posix(), "acs": [], "tasks": [], "packages": [], "verify": []}
    section = ""
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip().lower()
            continue
        m = AC.match(line)
        if m:
            spec["acs"].append({"id": m.group(1), "text": m.group(2).strip()})
        m = TASK.match(line)
        if m:
            spec["tasks"].append({"id": m.group(2), "text": m.group(3).strip(), "done": m.group(1).lower() == "x"})
        m = WP.match(line)
        if m and "work package" in section:
            spec["packages"].append(_package(m.group(1), m.group(2)))
        if "verify" in section and line.startswith("- "):
            spec["verify"] += CMD.findall(line)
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
    return pkg
