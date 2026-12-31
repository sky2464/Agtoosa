"""Ship phase (DEV-230): readiness, changelog, archive, plan update and retrospective.

``release`` refuses on any critical readiness failure and says why. ``retro`` proposes bounded
follow-ups as pending items in the retro file and a pending list; it never edits specs or the plan.
Deploying is a separate, explicit, human-confirmed step and never happens implicitly.
"""

import datetime
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import evidence as ev
from agtoosa.core.local_process import command_argv
from agtoosa.security import approvals
from agtoosa.security import policy as pol
from agtoosa.workflow import checkpoints
from agtoosa.workflow import release_plan
from agtoosa.workflow.release_transaction import ReleaseTransaction, shipping
from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import verify as vf

STORY_ID = re.compile(r"^DEV-\d+[a-z]?$")
OPEN_TASK = re.compile(r"^- \[ \] ", re.MULTILINE)
TITLE = re.compile(r"^# (DEV-\d+[a-z]?): (.+)$", re.MULTILINE)
QUEUE_HEADING = re.compile(r"^##\s+Next Development Queue\b", re.IGNORECASE)
MAX_PROPOSALS = 5
__benchmark_args__ = {"_drop_queue_rows": ("## Next Development Queue\n\n| 1 | DEV-012 | Fix parser |\n", "DEV-012")}


class ShipError(ValueError):
    pass


def _today() -> str:
    return datetime.date.today().isoformat()


def _spec(root: Path, story: str) -> Path:
    try:
        return sa.find_spec(root, story)
    except sa.SpecError as exc:
        archived = sorted((root / "docs" / "archive" / "specs").glob(f"spec-{story}-*.md"))
        if archived:
            return archived[0]
        raise ShipError(str(exc)) from exc


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def readiness(root: Path, story: str) -> List[Dict[str, str]]:
    """Part 0. Each item has severity ``critical`` (blocks) or ``warning``."""
    path = _spec(root, story)
    text = path.read_text(encoding="utf-8")
    items: List[Dict[str, str]] = []

    def note(sev: str, msg: str) -> None:
        items.append({"severity": sev, "message": msg})

    open_tasks = len(OPEN_TASK.findall(text))
    if open_tasks:
        note("critical", f"{open_tasks} task(s) are still open")
    if not (re.search(r"^- \[[xX]\] ", text, re.MULTILINE)):
        note("critical", "no completed tasks are recorded, so nothing was built or tracked")
    signature = approvals.spec_signature(root, story, path)
    if signature.problem:
        note("critical", signature.problem)
    elif signature.notice:
        note("warning", signature.notice)
    for msg in checkpoints.blockers(root, story):
        note("critical", msg)
    guard = ev.guard_completion(root, story)
    for reason in guard:
        note("critical", f"evidence: {reason}")
    for finding in vf.gate_fingerprints(root) + vf.gate_plan(root):
        note("critical", finding.message)
    gap = release_plan.story_problem(root, story)
    if gap:
        note("critical", f"release: {gap}; run `agtoosa release plan next {story}`")
    dirty = _git(root, "status", "--porcelain")
    if dirty.returncode == 0 and any(l for l in dirty.stdout.splitlines()
                                     if not l[3:].startswith(("docs/", "CHANGELOG.md", ".agtoosa/"))):
        note("warning", "the working tree has uncommitted changes outside docs/")
    return items


def _title(text: str, story: str) -> str:
    m = TITLE.search(text)
    return m.group(2).strip() if m else story


def _drop_queue_rows(text: str, story: str) -> tuple[str, bool]:
    """Remove the story's rows from the Next Development Queue section only."""
    row = re.compile(rf"^\|\s*\d+\s*\|\s*\**{re.escape(story)}\**\s*\|")
    kept, dropped, in_queue = [], False, False
    for line in text.splitlines():
        if line.startswith("## "):
            in_queue = bool(QUEUE_HEADING.match(line))
        if in_queue and row.match(line):
            dropped = True
            continue
        kept.append(line)
    end = "\n" if text.endswith("\n") or not text else ""
    return "\n".join(kept) + end, dropped


def _ensure_delivered_row(text: str, story: str, title: str, day: str, spec_name: str) -> tuple[str, bool]:
    """Make sure the plan carries a first-column Shipped row even when only a queue row existed."""
    pattern = re.compile(rf"^\| *{re.escape(story)} *\|", re.MULTILINE)
    if pattern.search(text):
        return text, False
    row = f"| {story} | {title.replace('|', '/')} | Shipped {day} | [spec](archive/specs/{spec_name}) |"
    marker = "## Delivered\n"
    header = "## Delivered\n\n| Story | Title | Status | Spec |\n|---|---|---|---|"
    if marker in text:
        start = text.index(marker)
        end = text.find("\n## ", start + len(marker))
        end = len(text) if end == -1 else end
        section = text[start:end].rstrip("\n") + "\n" + row + "\n"
        return text[:start] + section + text[end:], True
    base = text.rstrip("\n")
    return base + f"\n\n{header}\n{row}\n", True


def release(root: Path, story: str, version: Optional[str] = None) -> Dict[str, Any]:
    """Part 1: changelog entry, spec archive and plan update, in one run.

    In a project with a versioning rule the entry goes under the story's target version (DEV-343)."""
    with shipping(root, ShipError) as tx:
        return _stage_release(root, story, version, tx)


def _stage_release(root: Path, story: str, version: Optional[str], tx: ReleaseTransaction) -> Dict[str, Any]:
    if version and release_plan.rule(root):
        raise ShipError(f"this project plans its releases: move the story with `agtoosa release plan {version} {story}`, "
                        f"ship it, then run `agtoosa ship {version}`")
    path = _spec(root, story)
    text = tx.read(path)
    plan = root / release_plan.PLAN
    old = tx.read(plan)
    changelog = root / release_plan.CHANGELOG
    body = tx.read(changelog, "# Changelog\n")
    problems = readiness(root, story)
    critical = [p for p in problems if p["severity"] == "critical"]
    if critical:
        raise ShipError("readiness failed, not shipped: " + "; ".join(p["message"] for p in critical))
    title = _title(text, story)
    day = _today()
    heading = f"## {version} - {day}" if version else release_plan.changelog_heading(root, story)

    entry = f"- {story}: {title} (`docs/archive/specs/{path.name}`)"
    if f"{story}:" in body:
        raise ShipError(f"{story} already has a changelog entry")
    if version or heading not in body:
        marker = "\n## "
        first = body.find(marker)
        block = f"\n{heading}\n\n{entry}\n"
        body = (body[:first] + block + body[first:]) if first != -1 else body.rstrip("\n") + "\n" + block
    else:
        idx = body.index(heading) + len(heading)
        nxt = body.find("\n## ", idx)
        nxt = len(body) if nxt == -1 else nxt
        body = body[:nxt].rstrip("\n") + "\n" + entry + "\n" + body[nxt:]
    tx.write(changelog, body)

    archive_dir = root / "docs" / "archive" / "specs"
    target = archive_dir / path.name
    text = re.sub(r"(\*\*Status:\*\*)[^\n]*", r"\1 ✅ Shipped  ", text, count=1)
    tx.archive(path, target, text)
    # approvals and evidence are keyed by story id, so they stay valid next to the archived spec

    plan_updated = False
    if plan.is_file():
        new, _ = _drop_queue_rows(old, story)
        new = new.replace(f"(specs/{path.name})", f"(archive/specs/{path.name})")
        new = re.sub(rf"^(\| *{story} *\|[^|\n]*\|)[^|\n]*(\|)", lambda m: f"{m.group(1)} Shipped {day} {m.group(2)}",
                     new, count=1, flags=re.MULTILINE)
        new, _ = _ensure_delivered_row(new, story, title, day, path.name)
        rows = release_plan.table(root)
        if rows:
            new = release_plan.render_table(root, rows, new, shipped=story)
        if new != old:
            tx.write(plan, new)
            plan_updated = True
    warnings = [p["message"] for p in problems if p["severity"] == "warning"]
    sbom_path = ""
    try:
        from agtoosa.workflow import sbom as sb
        doc = sb.build(root, version=version or "")
        if doc["components"]:
            out = root / "docs" / "releases" / f"sbom-{story}.cdx.json"
            tx.write(out, json.dumps(doc, indent=2, sort_keys=True) + "\n")
            sbom_path = out.relative_to(root).as_posix()
        else:
            warnings.append("no dependency manifests found, so no SBOM was attached")
    except (OSError, ValueError) as exc:
        warnings.append(f"SBOM was not attached: {exc}")
    return {"story": story, "changelog": "CHANGELOG.md", "heading": heading,
            "archived_to": target.relative_to(root).as_posix(), "plan_updated": plan_updated, "sbom": sbom_path,
            "warnings": warnings}


def retro(root: Path, story: str) -> Dict[str, Any]:
    """Write a dated retrospective with evidence links and pending, never-applied proposals."""
    path = _spec(root, story)
    text = path.read_text(encoding="utf-8")
    report = ev.status(root, story)
    ledger = ev._read_ledger(root, story)
    failures = [e for e in ledger if e.get("kind") == "run" and e.get("exit_code") != 0]
    amendments = len(re.findall(r"^- .*\(after approval", text, re.MULTILINE))
    done = len(re.findall(r"^- \[[xX]\] ", text, re.MULTILINE))
    total = done + len(OPEN_TASK.findall(text))

    keep, stop, start, proposals = [], [], [], []
    if report["complete"]:
        keep.append(f"Every acceptance criterion is proven ({len(report['obligations'])} of {len(report['obligations'])}).")
    if failures:
        stop.append(f"{len(failures)} failing evidence run(s) were recorded before the criteria passed.")
        proposals.append(f"Review why {len(failures)} run(s) failed first and add a check that catches it earlier.")
    if amendments:
        stop.append(f"The spec was amended {amendments} time(s) after approval.")
        proposals.append("Tighten the spec template or clarify step so scope settles before approval.")
    for r in report["obligations"]:
        if r["state"] != ev.PROVEN:
            stop.append(f"{r['criterion']} is {r['state']}.")
            proposals.append(f"Prove {r['criterion']} with a recorded run.")
    if total and done == total:
        keep.append(f"All {total} tasks shipped as thin slices.")
    if not ledger:
        start.append("Record evidence with `agtoosa evidence run` so retros can link to it.")
        proposals.append("Adopt the evidence ledger for the next story.")
    start.append("Write the next retro while the commits are fresh.")
    proposals = proposals[:MAX_PROPOSALS]

    folder = root / "docs" / "retros"
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{_today()}-{story}.md"
    links = [f"- {r['criterion']}: {r['state']}, {r['reason']}" for r in report["obligations"]] or ["- no criteria found"]
    lines = [f"# Retrospective: {story} {_title(text, story)}", "", f"Date: {_today()}", "",
             "## Evidence", *links, "", "## Keep", *[f"- {k}" for k in keep or ["(nothing recorded)"]],
             "", "## Stop", *[f"- {k}" for k in stop or ["(nothing recorded)"]],
             "", "## Start", *[f"- {k}" for k in start], "",
             "## Proposed follow-ups (PENDING approval, not applied)",
             *[f"- [ ] [PENDING] {p}" for p in proposals or ["(none)"]], ""]
    out.write_text("\n".join(lines), encoding="utf-8")

    pending = root / ".agtoosa" / "proposals"
    pending.mkdir(parents=True, exist_ok=True)
    with (pending / "pending.jsonl").open("a", encoding="utf-8") as fh:
        for p in proposals:
            fh.write(json.dumps({"story": story, "proposal": p, "state": "pending", "at": _today()}) + "\n")
    return {"story": story, "retro": out.relative_to(root).as_posix(), "proposals": proposals, "applied": False}


def deploy(root: Path, story: str, confirm: Optional[str] = None) -> Dict[str, Any]:
    """Run the deploy hook from ``.agtoosa/ship.yml``. Only a person, only after typing the story id."""
    approvals.require_human()
    if confirm != story:
        raise ShipError(f"deploy is explicit: confirm by typing the story id ({story})")
    cfg = root / ".agtoosa" / "ship.yml"
    if not cfg.is_file():
        raise ShipError("no deploy hook: create .agtoosa/ship.yml with `deploy: <command>`")
    command = str(pol.parse_yaml(cfg.read_text(encoding="utf-8")).get("deploy") or "")
    if not command:
        raise ShipError(".agtoosa/ship.yml has no `deploy:` command")
    res = subprocess.run(command_argv(command), cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {"story": story, "command": command, "exit_code": res.returncode}
