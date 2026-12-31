"""Keep GitHub issues matching the Master-Plan (DEV-303, /ag-sync).

The Master-Plan is the source of truth. Existing issues are matched before any is created.
Changes made on GitHub come back as proposals; nothing here edits the plan or a spec.
``build`` is pure; ``fetch`` and ``apply`` reach GitHub through ``runner(argv, input_text)``,
which returns ``(exit_code, stdout)``.
"""

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set

from agtoosa.core import untrusted
from agtoosa.workflow import plan_sync as ps

START = "<!-- agtoosa-sync:start -->"
END = "<!-- agtoosa-sync:end -->"
BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
RECORD = re.compile(r"<!-- agtoosa-sync-state (\{.*?\}) -->")
MARKER = re.compile(r"<!-- agtoosa-story-id: (DEV-\d+[a-z]?) -->")
LABEL = re.compile(r"^agtoosa:(DEV-\d+[a-z]?)$", re.IGNORECASE)
TYPE_PREFIX = re.compile(r"^[a-z]+(\([^)]*\))?!?:\s*")
ID_PREFIX = re.compile(r"^DEV-\d+[a-z]?\s*:\s*")
ID_RANGE = re.compile(r"DEV-\d+[a-z]?(?:\s*(?:–|—|-|\bto\b)\s*(?:DEV-)?\d+)?")
SIMILAR = 0.3
OPEN = ("open", "in_progress")

Runner = Callable[[List[str], str], Any]


class SyncError(ValueError):
    pass


def _status(raw: str) -> str:
    value = ps.normalize_status(raw)
    return value if value in ("done", "in_progress") else "open"


def plan_stories(root: Path) -> Dict[str, Dict[str, Any]]:
    """Stories with the Master-Plan's word first; a spec's status only fills a gap.

    Status is ``done``, ``in_progress``, ``open`` or ``""`` when no document says.
    """
    master_path = root / "docs" / "Master-Plan.md"
    master = ps.parse_master_plan(master_path)
    text = master_path.read_text(encoding="utf-8", errors="replace") if master_path.is_file() else ""
    ticked = set(re.findall(r"^\|[^\n]*?[✅✔]\s*\**(DEV-\d+[a-z]?)\**\s*\|", text, re.MULTILINE))
    specs: Dict[str, Dict[str, Any]] = {}
    for path in ps._spec_paths(root):
        parsed = ps.parse_spec(path)
        if not parsed:
            continue
        line = ps.STATUS_LINE.search(path.read_text(encoding="utf-8", errors="replace"))
        specs[parsed["id"]] = {"title": parsed["title"], "status": _status(line.group(1)) if line else ""}
    out: Dict[str, Dict[str, Any]] = {}
    for sid in sorted(set(master) | set(specs)):
        row, spec = master.get(sid, {}), specs.get(sid, {})
        said = "done" if sid in ticked else (_status(row["status"]) if row.get("status") else "")
        entry = {"id": sid, "title": spec.get("title") or row.get("title") or sid, "status": said or spec.get("status", "")}
        if said and spec.get("status") and spec["status"] != said:
            entry["spec_disagrees"] = spec["status"]
        out[sid] = entry
    return out


def _words(title: str) -> Set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", ID_PREFIX.sub("", TYPE_PREFIX.sub("", title)).lower()))


def _record(body: str) -> Dict[str, str]:
    found = RECORD.search(body)
    try:
        data = json.loads(found.group(1)) if found else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def with_block(body: str, sid: str, title: str, state: str) -> str:
    """``body`` with the story marker and an up-to-date managed block; all other text is kept."""
    record = json.dumps({"state": state, "title": title}, sort_keys=True).replace(">", "\\u003e")
    block = f"{START}\nTracked from `docs/Master-Plan.md` as {sid} ({state}).\n<!-- agtoosa-sync-state {record} -->\n{END}"
    if BLOCK.search(body):
        body = BLOCK.sub(lambda _: block, body, count=1)
    else:
        body = f"{body.rstrip()}\n\n{block}".lstrip()
    if not MARKER.search(body):
        body = f"{body}\n\n<!-- agtoosa-story-id: {sid} -->"
    return body


def _named(issue: Dict[str, Any]) -> str:
    """The one story an issue says it is, by marker, then label, then title."""
    found = MARKER.search(issue.get("body") or "")
    if found:
        return found.group(1)
    for label in issue.get("labels", []):
        m = LABEL.match(label)
        if m:
            return m.group(1).upper()
    m = ID_PREFIX.match(TYPE_PREFIX.sub("", issue.get("title", "")))
    return m.group(0).split(":")[0].strip() if m else ""


def _is_epic(issue: Dict[str, Any]) -> bool:
    return issue.get("title", "").startswith("epic") or "epic" in issue.get("labels", [])


def _covered(issues: Iterable[Dict[str, Any]]) -> Set[str]:
    out: Set[str] = set()
    for issue in issues:
        if _is_epic(issue):
            for chunk in ID_RANGE.findall(f"{issue.get('title', '')}\n{issue.get('body') or ''}"):
                out.update(ps._extract_ids(chunk))
    return out


def _labels(have: List[str], sid: str, status: str, state: str) -> List[str]:
    keep = [x for x in have if state == "open" or not x.startswith("status-")]
    if not any(x.lower() == f"agtoosa:{sid}".lower() for x in keep):
        keep.append(f"agtoosa:{sid}")
    if state == "open" and status in OPEN:
        want = "status-in-progress" if status == "in_progress" else "status-backlog"
        keep = [x for x in keep if not x.startswith("status-") or x == want]
        if want not in keep:
            keep.append(want)
    return keep


def _titled(title: str) -> str:
    return title if TYPE_PREFIX.match(title) else "feat: " + ID_PREFIX.sub("", title)


def _linked_ops(story: Dict[str, Any], issue: Dict[str, Any], declined: bool, proposals: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    sid, status = story["id"], story["status"]
    state, reason = issue["state"], issue.get("state_reason") or ""
    body = issue.get("body") or ""
    record = _record(body)
    title = issue["title"]
    want = "closed" if status == "done" else "open" if status in OPEN else state

    def propose(kind: str, **more: Any) -> None:
        proposals.append({"story": sid, "number": issue["number"], "kind": kind, **more})

    if record.get("title") and title != record["title"]:
        if not declined:
            propose("title", plan=story["title"], github=untrusted.sanitize(title, 200))
            return None
        title = record["title"]
    if state == "closed" and status != "done":
        reopened_by_plan = record.get("state") == "closed" and status in OPEN
        if not declined and not reopened_by_plan:
            propose("dropped" if reason == "not_planned" else "closed", plan=status or "unknown")
            return None
        if not reopened_by_plan and status not in OPEN:
            return None
    if state == "open" and status == "done" and not declined and (record.get("state") == "closed" or reason == "reopened"):
        propose("reopened", plan=status)
        return None

    payload: Dict[str, Any] = {}
    if _titled(title) != issue["title"]:
        payload["title"] = _titled(title)
    if want != state:
        payload["state"] = want
        payload["state_reason"] = "completed" if want == "closed" else "reopened"
    linked = bool(MARKER.search(body))
    # Closed history is only touched to drop a status label: no new block, no rewritten body.
    if want == "open" or "state" in payload or not linked:
        new_body = with_block(body, sid, payload.get("title", title), want)
        if new_body != body:
            payload["body"] = new_body
    labels = _labels(issue.get("labels", []), sid, status, want)
    if sorted(labels) != sorted(issue.get("labels", [])):
        payload["labels"] = labels
    return {"op": "update", "story": sid, "number": issue["number"], "payload": payload} if payload else None


def build(stories: Dict[str, Dict[str, Any]], issues: List[Dict[str, Any]], decline: Iterable[str] = (),
          link: Optional[Dict[str, int]] = None, create: Iterable[str] = ()) -> Dict[str, List[Dict[str, Any]]]:
    """What to write to GitHub, what GitHub asks of the plan, and matches only a person can judge."""
    link, create, decline = dict(link or {}), set(create), set(decline)
    by_number = {i["number"]: i for i in issues}
    for sid, number in link.items():
        if sid not in stories or number not in by_number:
            raise SyncError(f"cannot link {sid} to #{number}: unknown story or issue")
    matches: Dict[str, List[Dict[str, Any]]] = {}
    claimed: Set[int] = set(link.values())
    for issue in issues:
        sid = _named(issue)
        if sid in stories and issue["number"] not in claimed and not _is_epic(issue):
            matches.setdefault(sid, []).append(issue)
            claimed.add(issue["number"])
    for sid, story in stories.items():
        words = _words(story["title"])
        for issue in issues:
            if sid not in matches and words and issue["number"] not in claimed and not _named(issue) and _words(issue["title"]) == words:
                matches[sid] = [issue]
                claimed.add(issue["number"])
    covered = _covered(issues)

    ops: List[Dict[str, Any]] = []
    proposals: List[Dict[str, Any]] = []
    review: List[Dict[str, Any]] = []
    for sid, story in stories.items():
        found = matches.get(sid, [])
        if sid in link:
            found = [by_number[link[sid]]] + [i for i in found if i["number"] != link[sid]]
        elif found:
            found = sorted(found, key=lambda i: (not MARKER.search(i.get("body") or ""), -i.get("comments", 0), i["number"]))
        if found:
            op = _linked_ops(story, found[0], sid in decline, proposals)
            if op:
                ops.append(op)
            for extra in found[1:]:
                if extra["state"] == "open":
                    ops.append({"op": "update", "story": sid, "number": extra["number"], "payload": {
                        "state": "closed", "state_reason": "duplicate", "comment": f"Duplicate of #{found[0]['number']}",
                        "labels": [x for x in extra.get("labels", []) if not x.startswith("status-")]}})
            continue
        if story["status"] not in OPEN or (sid in covered and sid not in create):
            continue
        words = _words(story["title"])
        similar = [i for i in issues if i["number"] not in claimed and not _is_epic(i)
                   and words and len(words & _words(i["title"])) / len(words | _words(i["title"])) >= SIMILAR]
        if similar and sid not in create:
            review.append({"story": sid, "title": story["title"], "candidates": [
                {"number": i["number"], "title": untrusted.sanitize(i["title"], 200), "state": i["state"]} for i in similar[:3]]})
            continue
        title = _titled(story["title"])
        labels = _labels([], sid, story["status"], "open") + ["source:agtoosa-sync", "enhancement"]
        ops.append({"op": "create", "story": sid, "payload": {"title": title, "body": with_block("", sid, title, "open"), "labels": labels}})

    offered = {c["number"] for r in review for c in r["candidates"]}
    for issue in issues:
        if issue["state"] == "open" and issue["number"] not in claimed | offered and not _named(issue) and not _is_epic(issue):
            proposals.append({"story": "", "number": issue["number"], "kind": "new-story",
                              "github": untrusted.sanitize(issue["title"], 200)})
    return {"ops": ops, "proposals": proposals, "review": review}


def _check_repo(repo: str) -> str:
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise SyncError("repo must look like owner/name")
    return repo


def detect_repo(runner: Runner) -> str:
    code, out = runner(["gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"], "")
    if code != 0:
        raise SyncError("could not find the GitHub repository: sign in with `gh auth login` or pass --repo owner/name")
    return _check_repo(out.strip())


def fetch(repo: str, runner: Runner) -> List[Dict[str, Any]]:
    """Every issue, open and closed, across all pages. Pull requests are not issues."""
    jq = (".[] | select(.pull_request == null) | {number, title, body, state, state_reason, comments, "
          "labels: [.labels[].name]}")
    code, out = runner(["gh", "api", "--paginate", f"repos/{_check_repo(repo)}/issues?state=all&per_page=100", "--jq", jq], "")
    if code != 0:
        raise SyncError("could not read issues from GitHub; nothing was changed")
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def apply(ops: List[Dict[str, Any]], repo: str, runner: Runner) -> List[str]:
    """Write the planned operations. Stops at the first failure and says what was done."""
    _check_repo(repo)
    done: List[str] = []

    def call(method: str, path: str, data: Dict[str, Any], what: str) -> None:
        if runner(["gh", "api", "-X", method, f"repos/{repo}/{path}", "--input", "-"], json.dumps(data))[0] != 0:
            raise SyncError(f"{what} failed; applied before it: {', '.join(done) or 'nothing'}")

    for op in ops:
        data = {k: v for k, v in op["payload"].items() if k != "comment"}
        what = f"{op['op']} {op['story']}"
        if op["op"] == "create":
            call("POST", "issues", data, what)
        else:
            if "comment" in op["payload"]:
                call("POST", f"issues/{op['number']}/comments", {"body": op["payload"]["comment"]}, what)
            call("PATCH", f"issues/{op['number']}", data, what)
        done.append(what)
    return done
