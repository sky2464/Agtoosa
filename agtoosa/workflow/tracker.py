"""Tracker mirror: neutral export, GitHub/Linear payloads and proposal-only import (DEV-238). Live sync is in issue_sync."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import spec_model as sm

PROPOSALS = Path(".agtoosa") / "proposals"
MARKER = "<!-- agtoosa-story-id: {id} -->"
FIELDS = ("title", "status")


class TrackerError(ValueError):
    pass


def stories(root: Path) -> List[Dict[str, Any]]:
    out = []
    for f in sorted((root / "docs" / "specs").glob("spec-DEV-*.md")):
        m = re.match(r"spec-(DEV-\d+[a-z]?)", f.name)
        if not m:
            continue
        s = sm.read(root, m.group(1))
        out.append({"id": s["story"], "title": s["title"], "status": s["status"], "acceptance": s["acs"], "spec": s["path"]})
    return out


def neutral(root: Path) -> Dict[str, Any]:
    """Deterministic: no timestamps, so exporting twice gives identical bytes."""
    return {"format": "agtoosa-neutral", "version": 1, "stories": stories(root)}


def issue_payload(story: Dict[str, Any]) -> Dict[str, Any]:
    done = "done" in story["status"].lower() or "✅" in story["status"]
    body = [f"## Summary\n\n{story['title']}", "", "| Field | Value |", "|---|---|", f"| Story ID | `{story['id']}` |", f"| Status | {story['status']} |", "",
            "### Acceptance criteria", *[f"- [{'x' if done else ' '}] {a['id']} {a['text']}" for a in story["acceptance"]], "",
            f"_`docs/Master-Plan.md` is authoritative; accept changes only through `spec amend` or `task`._", "", MARKER.format(id=story["id"])]
    return {"title": f"{story['id']}: {story['title']}", "body": "\n".join(body), "labels": ["story", "status:done" if done else "status:open"], "state": "closed" if done else "open"}


def linear_payload(story: Dict[str, Any]) -> Dict[str, Any]:
    p = issue_payload(story)
    return {"title": p["title"], "description": p["body"], "labels": p["labels"], "externalId": story["id"]}


def import_proposals(root: Path, doc: Dict[str, Any]) -> Path:
    """Tracker edits become pending proposals. Plan and specs are never touched."""
    if not isinstance(doc, dict) or not isinstance(doc.get("stories"), list):
        raise TrackerError("expected the neutral format: {\"stories\": [...]}")
    current = {s["id"]: s for s in stories(root)}
    props = []
    for s in doc["stories"]:
        if not isinstance(s, dict) or s.get("id") not in current:
            props.append({"story": str(s.get("id") if isinstance(s, dict) else s)[:20], "kind": "unknown-story"})
            continue
        for f in FIELDS:
            if f in s and s[f] != current[s["id"]][f]:
                props.append({"story": s["id"], "kind": "change", "field": f, "from": current[s["id"]][f], "to": str(s[f])[:300],
                              "apply_with": f"agtoosa spec amend {s['id']}"})
    n = 1 + max([int(p.stem.split("-")[-1]) for p in (root / PROPOSALS).glob("tracker-*.json")] or [0]) if (root / PROPOSALS).is_dir() else 1
    path = root / PROPOSALS / f"tracker-{n}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"status": "pending", "proposals": props}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path
