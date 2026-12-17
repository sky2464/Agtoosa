"""Tracker mirror: neutral export, GitHub issue payloads, idempotent sync plan and proposal-only import (DEV-238)."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import spec_model as sm

PROPOSALS = Path(".agtoosa") / "proposals"
MARKER = "<!-- agtoosa-story-id: {id} -->"
MARKER_RE = re.compile(r"<!-- agtoosa-story-id: (DEV-\d+) -->")
FIELDS = ("title", "status")


class TrackerError(ValueError):
    pass


def stories(root: Path) -> List[Dict[str, Any]]:
    out = []
    for f in sorted((root / "docs" / "specs").glob("spec-DEV-*.md")):
        m = re.match(r"spec-(DEV-\d+)", f.name)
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


def sync_plan(desired: List[Dict[str, Any]], existing: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Create, update or leave alone, found by the story-id marker so reruns never duplicate."""
    by_story: Dict[str, Dict[str, Any]] = {}
    for issue in existing:
        m = MARKER_RE.search(str(issue.get("body", "")))
        if m:
            by_story.setdefault(m.group(1), issue)
    ops = []
    for s in desired:
        want = issue_payload(s)
        have = by_story.get(s["id"])
        if have is None:
            ops.append({"op": "create", "story": s["id"], "payload": want})
        elif have.get("body") != want["body"] or have.get("title") != want["title"] or have.get("state") != want["state"]:
            ops.append({"op": "update", "story": s["id"], "number": have["number"], "payload": want})
    return ops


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


def apply_github(ops: List[Dict[str, Any]], repo: str, runner: Any) -> List[str]:
    """Run the planned operations through the GitHub CLI. ``runner(argv, input_text)`` returns the exit code."""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise TrackerError("repo must look like owner/name")
    done = []
    for op in ops:
        p = op["payload"]
        data = json.dumps({"title": p["title"], "body": p["body"], "labels": p["labels"], "state": p["state"]} if op["op"] == "update"
                          else {"title": p["title"], "body": p["body"], "labels": p["labels"]})
        argv = ["gh", "api", "-X", "PATCH" if op["op"] == "update" else "POST",
                f"repos/{repo}/issues/{op['number']}" if op["op"] == "update" else f"repos/{repo}/issues", "--input", "-"]
        if runner(argv, data) != 0:
            raise TrackerError(f"{op['op']} of {op['story']} failed; stopped after {len(done)} operation(s)")
        done.append(f"{op['op']} {op['story']}")
    return done
