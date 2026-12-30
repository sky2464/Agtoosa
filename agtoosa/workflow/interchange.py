"""Cross-framework interchange with Spec Kit, OpenSpec, BMAD and Kiro, with an explicit loss report (DEV-240).

Import is proposal-only: it writes a pending proposal and never touches specs or the Master-Plan.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.core import schema_check, untrusted
from agtoosa.workflow import spec_model as sm

FRAMEWORKS = ("speckit", "openspec", "bmad", "kiro")
ALWAYS_LOST = ("work_packages", "tracker_link", "priority")
UNSUPPORTED = {"speckit": ("status", "notes"), "openspec": ("status", "notes"), "bmad": ("notes",), "kiro": ("status",)}
KIRO_TASK = re.compile(r"^\s*- \[([ xX])\]\*?\s+(?:(\d+(?:\.\d+)*)\.?\s+)?(.+)$")
KIRO_DEPENDS = re.compile(r"^\s*[-*]\s+_(?:Depends(?: on)?|Dependencies):\s*(.+?)_\s*$", re.IGNORECASE)
PROPOSALS = Path(".agtoosa") / "proposals"


class InterchangeError(ValueError):
    pass


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:50] or "story"


def manifest_from_spec(root: Path, story: str) -> Dict[str, Any]:
    s = sm.read(root, story)
    tasks: List[Dict[str, Any]] = [{"text": t["text"], "done": t["done"]} for t in s["tasks"]]
    place = {t["id"]: i for i, t in enumerate(s["tasks"], 1)}
    inside = {p["id"]: [t for t in p.get("tasks", []) if t in place] for p in s["packages"]}
    for p in s["packages"]:  # tasks inherit the order of the packages that hold them
        before = {place[t] for d in p["depends"] for t in inside.get(d, [])}
        for t in inside[p["id"]]:
            found = {int(n) for n in tasks[place[t] - 1].get("depends", [])} | before - {place[t]}
            if found:
                tasks[place[t] - 1]["depends"] = [str(n) for n in sorted(found)]
    manifest = {"story": story, "title": s["title"], "status": s["status"], "acceptance": [a["text"] for a in s["acs"]],
                "tasks": tasks, "notes": []}
    schema_check.require_contract("interchange-manifest", manifest)
    return manifest


def _box(done: bool) -> str:
    return "x" if done else " "


def export(m: Dict[str, Any], fw: str) -> Dict[str, str]:
    if fw not in FRAMEWORKS:
        raise InterchangeError(f"framework must be one of {', '.join(FRAMEWORKS)}")
    s, t = slug(m["title"]), m["tasks"]
    acs = m["acceptance"]
    if fw == "speckit":
        spec = f"# Feature Specification: {m['title']}\n\n## Requirements\n\n" + "\n".join(f"- **FR-{i:03d}**: {a}" for i, a in enumerate(acs, 1)) + "\n"
        tasks = "# Tasks\n\n" + "\n".join(f"- [{_box(x['done'])}] T{i:03d} {x['text']}" for i, x in enumerate(t, 1)) + "\n"
        return {f"specs/{s}/spec.md": spec, f"specs/{s}/tasks.md": tasks}
    if fw == "openspec":
        spec = f"# {m['title']} Specification\n\n## Requirements\n\n" + "\n\n".join(f"### Requirement: {a}" for a in acs) + "\n"
        tasks = "## Tasks\n\n" + "\n".join(f"- [{_box(x['done'])}] {i}.1 {x['text']}" for i, x in enumerate(t, 1)) + "\n"
        return {f"openspec/specs/{s}/spec.md": spec, f"openspec/changes/{s}/tasks.md": tasks}
    if fw == "bmad":
        body = (f"# Story: {m['title']}\n\nStatus: {m['status'] or 'Draft'}\n\n## Acceptance Criteria\n\n" + "\n".join(f"{i}. {a}" for i, a in enumerate(acs, 1))
                + "\n\n## Tasks / Subtasks\n\n" + "\n".join(f"- [{_box(x['done'])}] {x['text']}" for x in t) + "\n")
        return {f"docs/stories/{s}.md": body}
    req = (f"# Requirements Document\n\n## Introduction\n\n{m['title']}\n\n## Requirements\n\n### Requirement 1\n\n**User Story:** {m['title']}\n\n#### Acceptance Criteria\n\n"
           + "\n".join(f"{i}. {a}" for i, a in enumerate(acs, 1)) + "\n")
    tasks = "# Implementation Plan\n\n" + "\n".join(_kiro_task(i, x) for i, x in enumerate(t, 1)) + "\n"
    files = {f".kiro/specs/{s}/requirements.md": req, f".kiro/specs/{s}/tasks.md": tasks}
    for note in m.get("notes", []):
        files[f".kiro/steering/{slug(note[:30])}.md"] = note + "\n"
    return files


def _kiro_task(place: int, task: Dict[str, Any]) -> str:
    """A Kiro task under its own number, with its dependencies in the style of Kiro's ``_Requirements: 1.1_`` line."""
    number = task.get("number") or str(place)
    indent = "  " * number.count(".")
    line = f"{indent}- [{_box(task['done'])}] {number}{'' if '.' in number else '.'} {task['text']}"
    return line + (f"\n{indent}  - _Depends: {', '.join(task['depends'])}_" if task.get("depends") else "")


def _kiro_tasks(text: str) -> List[Dict[str, Any]]:
    """Tasks and sub-tasks of a Kiro ``tasks.md`` with the task numbers each one depends on."""
    out: List[Dict[str, Any]] = []
    for line in text.splitlines():
        task = KIRO_TASK.match(line)
        if task:
            out.append({"text": untrusted.sanitize(task.group(3), 300), "done": task.group(1).lower() == "x"})
            if task.group(2) and task.group(2) != str(len(out)):
                out[-1]["number"] = task.group(2)
            continue
        needs = KIRO_DEPENDS.match(line)
        if needs and out:
            out[-1]["depends"] = out[-1].get("depends", []) + re.findall(r"\d+(?:\.\d+)*", needs.group(1))
    return out


def _tasks(text: str) -> List[Dict[str, Any]]:
    out = []
    for line in text.splitlines():
        mm = re.match(r"^- \[([ xX])\]\s+(?:T\d+\s+|\d+(?:\.\d+)?\.?\s+)?(.+)$", line)
        if mm:
            out.append({"text": untrusted.sanitize(mm.group(2), 300), "done": mm.group(1).lower() == "x"})
    return out


def parse(files: Dict[str, str], fw: str) -> Dict[str, Any]:
    if fw not in FRAMEWORKS:
        raise InterchangeError(f"framework must be one of {', '.join(FRAMEWORKS)}")
    m: Dict[str, Any] = {"title": "", "status": "", "acceptance": [], "tasks": [], "notes": []}
    for path, text in sorted(files.items()):
        base = path.rsplit("/", 1)[-1]
        if base == "tasks.md":
            m["tasks"] += _kiro_tasks(text) if fw == "kiro" else _tasks(text)
        elif ".kiro/steering/" in path:
            m["notes"].append(untrusted.sanitize(text.strip(), 2000))
        elif fw == "speckit" and base == "spec.md":
            t = re.search(r"^# Feature Specification: (.+)$", text, re.M)
            m["title"] = t.group(1).strip() if t else m["title"]
            m["acceptance"] = [untrusted.sanitize(x, 400) for x in re.findall(r"^- \*\*FR-\d+\*\*:\s*(.+)$", text, re.M)]
        elif fw == "openspec" and base == "spec.md":
            t = re.search(r"^# (.+) Specification$", text, re.M)
            m["title"] = t.group(1).strip() if t else m["title"]
            m["acceptance"] = [untrusted.sanitize(x, 400) for x in re.findall(r"^### Requirement:\s*(.+)$", text, re.M)]
        elif fw == "bmad":
            t = re.search(r"^# Story: (.+)$", text, re.M)
            st = re.search(r"^Status:\s*(.+)$", text, re.M)
            m["title"] = t.group(1).strip() if t else ""
            m["status"] = st.group(1).strip() if st else ""
            m["acceptance"] = [untrusted.sanitize(x, 400) for x in re.findall(r"^\d+\.\s+(.+)$", text.split("## Tasks")[0], re.M)]
            m["tasks"] += _tasks(text.split("## Tasks", 1)[1]) if "## Tasks" in text else []
        elif fw == "kiro" and base == "requirements.md":
            t = re.search(r"\*\*User Story:\*\*\s*(.+)$", text, re.M)
            m["title"] = t.group(1).strip() if t else ""
            m["acceptance"] = [untrusted.sanitize(x, 400) for x in re.findall(r"^\d+\.\s+(.+)$", text, re.M)]
    m["title"] = untrusted.sanitize(m["title"], 200)
    return m


def loss_report(source: Dict[str, Any], fw: str, parsed: Dict[str, Any]) -> Dict[str, Any]:
    lost = list(ALWAYS_LOST)
    for f in ("title", "status", "acceptance", "notes"):
        if source.get(f) and source.get(f) != parsed.get(f):
            lost.append(f)
    before, after = source.get("tasks") or [], parsed.get("tasks") or []
    if [(t["text"], t["done"]) for t in before] != [(t["text"], t["done"]) for t in after] and before:
        lost.append("tasks")
    if any(t.get("depends") for t in before) and [t.get("depends") for t in before] != [t.get("depends") for t in after]:
        lost.append("task_dependencies")
    report = {"framework": fw, "lost": sorted(set(lost)), "unsupported_by_framework": list(UNSUPPORTED[fw])}
    schema_check.require_contract("interchange-loss-report", report)
    return report


def import_proposal(root: Path, files: Dict[str, str], fw: str) -> Path:
    m = parse(files, fw)
    if not m["title"]:
        raise InterchangeError("no title found; is this a " + fw + " layout?")
    doc = {"status": "pending", "framework": fw, "proposal": m, "apply_with": "agtoosa spec new / spec amend"}
    schema_check.require_contract("interchange-proposal", doc)
    n = 1 + max([int(p.stem.split("-")[-1]) for p in (root / PROPOSALS).glob("interchange-*.json")] or [0]) if (root / PROPOSALS).is_dir() else 1
    path = root / PROPOSALS / f"interchange-{n}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_dir(base: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for p in sorted(base.rglob("*.md")):
        if p.is_symlink() or p.stat().st_size > 200_000:
            continue
        out[p.relative_to(base).as_posix()] = p.read_text(encoding="utf-8", errors="replace")
        if len(out) > 200:
            raise InterchangeError("too many files")
    return out
