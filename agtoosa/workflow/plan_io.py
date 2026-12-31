"""Plan import and export with dry run, loss report and undo (DEV-257). Dependency-free: Excel is not read."""

import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.core import untrusted
from agtoosa.core.story_ids import story_number
from agtoosa.security import policy as pol
from agtoosa.workflow import planning as pl

BACKUPS = Path(".agtoosa") / "plan-imports"
MAX_ROWS = 5000
FIELDS = ("id", "title", "description", "priority", "status", "due", "estimate", "tags", "assignee", "depends_on")
SYNONYMS = {
    "id": ("id", "key", "story", "story id", "uid"), "title": ("title", "name", "summary", "task", "task name"),
    "description": ("description", "details", "notes", "body"), "priority": ("priority", "prio"),
    "status": ("status", "state"), "due": ("due", "due date", "deadline", "finish", "end"),
    "estimate": ("estimate", "estimate days", "days", "effort", "duration days"), "tags": ("tags", "labels", "label"),
    "assignee": ("assignee", "owner", "assigned to"), "depends_on": ("depends_on", "depends on", "dependencies", "predecessors"),
}
STATUS_WORDS = {"backlog": "backlog", "todo": "backlog", "to do": "backlog", "open": "backlog", "new": "backlog", "ready": "ready",
                "in progress": "in_progress", "in_progress": "in_progress", "doing": "in_progress", "started": "in_progress",
                "blocked": "blocked", "on hold": "blocked", "done": "done", "closed": "done", "complete": "done", "completed": "done"}


def read_rows(path: Path) -> List[Dict[str, Any]]:
    suffix = path.suffix.lower()
    data = path.read_bytes()
    if suffix == ".csv":
        return [dict(r) for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig", errors="replace")))]
    if suffix == ".json":
        doc = json.loads(data.decode("utf-8", errors="replace"))
        if isinstance(doc, dict) and isinstance(doc.get("stories"), dict):
            return [dict(v, id=k) for k, v in doc["stories"].items() if isinstance(v, dict)]
        if isinstance(doc, list) and all(isinstance(r, dict) for r in doc):
            return doc
        raise pl.PlanError("JSON must be a list of objects or a plan with a stories object")
    if suffix in (".yml", ".yaml"):
        try:
            doc = pol.parse_yaml(data.decode("utf-8", errors="replace"))
        except pol.PolicyError as exc:
            raise pl.PlanError(f"cannot read YAML ({exc}); export to CSV or JSON") from exc
        if isinstance(doc, dict) and isinstance(doc.get("stories"), dict):
            return [dict(v, id=k) for k, v in doc["stories"].items() if isinstance(v, dict)]
        raise pl.PlanError("YAML must be a plan with a stories mapping; export to CSV or JSON otherwise")
    if suffix == ".xml":
        return _project_xml(data)
    if suffix in (".xlsx", ".xls"):
        raise pl.PlanError("Excel files are not read by the core (it stays dependency-free); save the sheet as CSV and import that")
    raise pl.PlanError(f"unsupported file type '{suffix}'; use csv, json, yaml or MS Project xml")


def _project_xml(data: bytes) -> List[Dict[str, Any]]:
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise pl.PlanError("XML with a DOCTYPE or entities is refused")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise pl.PlanError(f"cannot parse XML: {exc}") from exc
    rows = []
    for t in root.iter():
        if not t.tag.endswith("Task") or t.tag.endswith("Tasks"):
            continue
        g = {c.tag.split("}")[-1]: (c.text or "").strip() for c in t}
        if not g.get("Name"):
            continue
        row: Dict[str, Any] = {"title": g["Name"], "description": g.get("Notes", "")}
        m = re.fullmatch(r"PT(\d+)H.*", g.get("Duration", ""))
        if m:
            row["estimate"] = str(int(m.group(1)) / 8)
        if g.get("Finish"):
            row["due"] = g["Finish"][:10]
        if g.get("PercentComplete") == "100":
            row["status"] = "done"
        rows.append(row)
    return rows


def build_mapping(columns: List[str], overrides: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """field -> source column."""
    low = {c.lower().strip(): c for c in columns}
    mapping: Dict[str, str] = {}
    for field, names in SYNONYMS.items():
        for n in names:
            if n in low:
                mapping[field] = low[n]
                break
    for col, field in (overrides or {}).items():
        if field not in FIELDS:
            raise pl.PlanError(f"cannot map to '{field}'; fields are {', '.join(FIELDS)}")
        if col not in columns:
            raise pl.PlanError(f"no column '{col}' in the file")
        mapping[field] = col
    return mapping


def convert(rows: List[Dict[str, Any]], mapping: Dict[str, str], existing: Dict[str, Any]) -> Dict[str, Any]:
    if len(rows) > MAX_ROWS:
        raise pl.PlanError(f"{len(rows)} rows; the limit is {MAX_ROWS}")
    nums = [story_number(i) for i in existing["stories"]] or [0]
    nxt = max(nums) + 1
    accepted: Dict[str, Dict[str, Any]] = {}
    invalid: List[Dict[str, Any]] = []
    signals = 0
    people = set(existing.get("people", {}))
    rownum: Dict[str, int] = {}
    for n, row in enumerate(rows, 2):
        get = lambda f: str(row.get(mapping[f]) or "").strip() if f in mapping else ""  # noqa: E731
        why = None
        title = untrusted.sanitize(get("title"), 200)
        if not title:
            why = "no title"
        sid = get("id")
        if not why:
            if sid and not pl.ID.match(sid):
                sid = ""
            if sid and (sid in existing["stories"] or sid in accepted):
                why = f"{sid} already exists"
            if not sid and not why:
                sid, nxt = f"DEV-{nxt:03d}", nxt + 1
        story: Dict[str, Any] = {"title": title, "status": "backlog"}
        if not why and get("status"):
            word = STATUS_WORDS.get(get("status").lower())
            if word is None:
                why = f"unknown status '{untrusted.label(get('status'))}'"
            else:
                story["status"] = word
        if not why and get("estimate"):
            try:
                story["estimate"] = float(get("estimate"))
                if story["estimate"] < 0:
                    why = "negative estimate"
            except ValueError:
                why = f"estimate '{untrusted.label(get('estimate'))}' is not a number"
        if not why and get("due"):
            try:
                pl._day(get("due"), "due")
                story["due"] = get("due")
            except pl.PlanError:
                why = f"due '{untrusted.label(get('due'))}' is not a date"
        if not why:
            if get("description"):
                story["description"] = untrusted.sanitize(get("description"), 2000)
                signals += len(untrusted.injection_signals(get("description")))
            if get("priority"):
                story["priority"] = untrusted.label(get("priority"), 20)
            if get("tags"):
                story["tags"] = [untrusted.label(t, 30) for t in re.split(r"[;,|]", get("tags")) if t.strip()]
            if get("depends_on"):
                story["depends_on"] = [d.strip() for d in re.split(r"[;,|]", get("depends_on")) if d.strip()]
            if get("assignee"):
                who = untrusted.label(get("assignee"), 40)
                if who in people:
                    story["assignee"] = who
                else:
                    why = f"assignee '{who}' is not in people (add them first)"
        if why:
            invalid.append({"row": n, "reason": why})
        else:
            accepted[sid] = story
            rownum[sid] = n
    changed = True
    while changed:
        changed = False
        for sid in sorted(accepted):
            bad = [d for d in accepted[sid].get("depends_on", []) if d not in existing["stories"] and d not in accepted]
            if bad:
                invalid.append({"row": rownum[sid], "reason": "depends on unknown story " + untrusted.label(bad[0], 20)})
                del accepted[sid]
                changed = True
    dropped = sorted(set(c for r in rows[:1] for c in r) - set(mapping.values()))
    return {"stories": accepted, "invalid": invalid, "dropped_columns": dropped, "injection_signals": signals}


def preview(root: Path, path: Path, overrides: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    rows = read_rows(path)
    cols = list(rows[0]) if rows else []
    mapping = build_mapping(cols, overrides)
    res = convert(rows, mapping, pl.load(root))
    res["mapping"] = mapping
    res["rows"] = len(rows)
    return res


def apply(root: Path, path: Path, overrides: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    res = preview(root, path, overrides)
    plan_path = root / pl.PLAN
    before = plan_path.read_bytes() if plan_path.is_file() else None
    plan = pl.load(root)
    plan["stories"].update(res["stories"])
    pl.save(root, plan)
    (root / BACKUPS).mkdir(parents=True, exist_ok=True)
    n = 1 + max([int(p.stem) for p in (root / BACKUPS).glob("*.json") if p.stem.isdigit()] or [0])
    (root / BACKUPS / f"{n}.json").write_text(json.dumps({"existed": before is not None, "plan": before.decode("utf-8") if before else ""}), encoding="utf-8")
    res["import_id"] = n
    return res


def undo(root: Path, import_id: Optional[int] = None) -> int:
    files = sorted((root / BACKUPS).glob("*.json"), key=lambda p: int(p.stem)) if (root / BACKUPS).is_dir() else []
    if not files:
        raise pl.PlanError("no import to undo")
    target = files[-1] if import_id is None else next((p for p in files if p.stem == str(import_id)), None)
    if target is None:
        raise pl.PlanError(f"no import {import_id}")
    if target != files[-1]:
        raise pl.PlanError("only the latest import can be undone")
    rec = json.loads(target.read_text(encoding="utf-8"))
    if rec["existed"]:
        (root / pl.PLAN).write_bytes(rec["plan"].encode("utf-8"))
    else:
        (root / pl.PLAN).unlink(missing_ok=True)
    target.unlink()
    return int(target.stem)


# ---- export -------------------------------------------------------------------------------------

def _yaml(value: Any, indent: int = 0) -> str:
    pad = "  " * indent
    if isinstance(value, dict):
        if not value:
            return "{}"
        out = []
        for k in sorted(value):
            v = value[k]
            if isinstance(v, (dict, list)) and v:
                out.append(f"{pad}{k}:\n{_yaml(v, indent + 1)}")
            else:
                out.append(f"{pad}{k}: {_yaml(v)}")
        return "\n".join(out)
    if isinstance(value, list):
        return "\n".join(f"{pad}- {_yaml(v)}" for v in value) if value else "[]"
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(str(value))


def export(plan: Dict[str, Any], fmt: str) -> str:
    if fmt == "json":
        return pl.dump(plan)
    if fmt == "yaml":
        return _yaml(plan) + "\n"
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["id", "title", "status", "assignee", "estimate", "actual", "due", "depends_on", "tags"])
        for sid in sorted(plan["stories"]):
            s = plan["stories"][sid]
            w.writerow([sid, s.get("title", ""), s.get("status", "backlog"), s.get("assignee", ""), s.get("estimate", ""), s.get("actual", ""),
                        s.get("due", ""), ";".join(s.get("depends_on", [])), ";".join(s.get("tags", []))])
        return buf.getvalue()
    raise pl.PlanError("format must be csv, json or yaml")
