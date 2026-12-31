"""Plan health, readiness and a local dashboard (DEV-241).

Parses the Master-Plan, cross-references specs, git history and the evidence ledger, and scores
health from independent factors. A factor that cannot be measured is ``None`` ("unknown") and is
shown as unknown; it is never counted as healthy or as unhealthy.
"""

import datetime
import html
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import evidence as ev
from agtoosa.workflow import plan_sync, planning, release_plan

STORY = re.compile(r"\bDEV-\d+[a-z]?\b")
LINK = re.compile(r"\]\(((?:archive/)?specs/[^)\s]+\.md)\)")
STALE_DAYS = 30


@dataclass
class Factor:
    name: str
    value: Optional[float]  # 0..1, None = unknown
    detail: str
    items: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "value": None if self.value is None else round(self.value, 3),
                "known": self.value is not None, "detail": self.detail, "items": self.items}


def _git(root: Path, *args: str) -> Optional[str]:
    try:
        res = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return None
    return res.stdout if res.returncode == 0 else None


ID_CELL = re.compile(r"^(?:DEV-\d+[a-z]?(?:\s*(?:,|–|-|to)\s*(?:DEV-)?\d+[a-z]?)*)$")
DONE_WORDS = ("shipped", "delivered", "done", "implemented", "verified", "complete")
STATUS_HEADERS = {"status", "state", "shipped", "delivered", "done"}


def expand_ids(cell: str) -> List[str]:
    """``DEV-001``, ``DEV-001, DEV-002`` and ``DEV-052–DEV-055`` (a range) all become story ids."""
    cell = cell.replace("**", "").replace("✅", "").strip()
    if not ID_CELL.match(cell):
        return []
    ids: List[str] = []
    for part in re.split(r"\s*,\s*", cell):
        bounds = re.findall(r"\d+", part)
        if re.search(r"–|-\s*(?:DEV-)?\d|\bto\b", part) and len(bounds) == 2:
            lo, hi = int(bounds[0]), int(bounds[1])
            ids += [f"DEV-{n:03d}" for n in range(lo, hi + 1)] if 0 <= hi - lo <= 200 else []
        elif bounds:
            letter = re.search(r"\d([a-z])$", part)
            ids.append(f"DEV-{int(bounds[0]):03d}{letter.group(1) if letter else ''}")
    return ids


def parse_plan(root: Path) -> Dict[str, Any]:
    plan = root / "docs" / "Master-Plan.md"
    if not plan.is_file():
        return {"present": False, "rows": [], "unparsed": []}
    rows: List[Dict[str, Any]] = []
    header: Optional[List[str]] = None
    for n, line in enumerate(plan.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("|"):
            header = None
            continue
        if re.match(r"^\|[\s:|-]+\|$", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            header = [c.replace("*", "").strip().lower() for c in cells]
        # A story table without a status column lists work still to be done.
        queued = "story" in header and "spec" in header and not STATUS_HEADERS & set(header)
        ids = [i for c in cells[:3] for i in expand_ids(c)]
        if not ids:
            continue
        status = "" if queued else next((c for c in cells if re.match(r"(?i)(planned|in progress|tasks complete|shipped|delivered|done|✅|queued)", c)), "")
        for sid in dict.fromkeys(ids):
            rows.append({"id": sid, "line": n, "status": status if len(ids) == 1 else "", "queued": queued, "links": LINK.findall(line),
                         "tracker_only": "tracker only" in line.lower()})
    return {"present": True, "rows": rows, "unparsed": []}


def _specs(root: Path) -> Dict[str, Path]:
    out: Dict[str, Path] = {}
    for base in (root / "docs" / "specs", root / "docs" / "archive" / "specs"):
        for p in sorted(base.glob("spec-DEV-*.md")) if base.is_dir() else []:
            m = STORY.search(p.name)
            if m:
                out.setdefault(m.group(0), p)
    return out


def _spec_status(path: Path) -> str:
    return plan_sync.spec_status(path.read_text(encoding="utf-8")).lstrip("✅✔ ").lower()


def factor_parse(plan: Dict[str, Any]) -> Factor:
    if not plan["present"]:
        return Factor("plan has story rows", None, "docs/Master-Plan.md not found",
                      [{"item": "docs/Master-Plan.md", "fix": "run `agtoosa init` to create it"}])
    if not plan["rows"]:
        return Factor("plan has story rows", 0.0, "no table row starts with a story id",
                      [{"item": "Master-Plan tables", "fix": "start story rows with `| DEV-n |` or `| n | DEV-n |`"}])
    return Factor("plan has story rows", 1.0, f"{len(plan['rows'])} story rows parsed")


def factor_links(root: Path, plan: Dict[str, Any]) -> Factor:
    links = [(r["id"], l) for r in plan["rows"] for l in r["links"]]
    if not links:
        return Factor("spec links resolve", None, "no spec links in the plan")
    bad = [(s, l) for s, l in links if not (root / "docs" / l).is_file()]
    return Factor("spec links resolve", 1 - len(bad) / len(links), f"{len(links) - len(bad)} of {len(links)} links resolve",
                  [{"item": f"{s}: {l}", "fix": "fix the link or restore the spec file"} for s, l in bad])


def factor_orphans(root: Path, plan: Dict[str, Any]) -> Factor:
    specs = _specs(root)
    if not specs:
        return Factor("no orphan specs", None, "no specs on disk")
    planned = {r["id"] for r in plan["rows"]}
    orphans = sorted(s for s in specs if s not in planned)
    return Factor("no orphan specs", 1 - len(orphans) / len(specs), f"{len(specs) - len(orphans)} of {len(specs)} specs are in the plan",
                  [{"item": f"{s} ({specs[s].name})", "fix": f"add {s} to docs/Master-Plan.md or archive the spec"} for s in orphans])


def factor_untracked_rows(root: Path, plan: Dict[str, Any]) -> Factor:
    specs = _specs(root)
    rows = [r for r in plan["rows"] if not r["tracker_only"]]
    if not rows:
        return Factor("rows have specs", None, "no rows to check")
    missing = [r for r in rows if r["id"] not in specs and not r["links"]]
    return Factor("rows have specs", 1 - len(missing) / len(rows), f"{len(rows) - len(missing)} of {len(rows)} rows have a spec",
                  [{"item": r["id"], "fix": f"write docs/specs/spec-{r['id']}-<slug>.md or mark the row 'tracker only'"} for r in missing])


def factor_consistency(root: Path, plan: Dict[str, Any]) -> Factor:
    specs = _specs(root)
    checked, bad = 0, []
    for r in plan["rows"]:
        if r["id"] in specs and r["queued"]:
            checked += 1
            spec_status = _spec_status(specs[r["id"]])
            if spec_status.startswith(DONE_WORDS):
                bad.append({"item": f"{r['id']}: still queued, spec says '{spec_status}'",
                            "fix": f"check `agtoosa ship {r['id']} --readiness`, then release it or move the row out of the queue"})
        elif r["id"] in specs and r["status"]:
            checked += 1
            spec_done = _spec_status(specs[r["id"]]).startswith(DONE_WORDS)
            plan_done = r["status"].lower().lstrip("✅ ").startswith(DONE_WORDS)
            if spec_done != plan_done:
                bad.append({"item": f"{r['id']}: plan says '{r['status']}', spec says '{_spec_status(specs[r['id']])}'",
                            "fix": "bring the plan row and the spec status into agreement"})
    if not checked:
        return Factor("plan matches specs", None, "no rows carry a status to compare")
    return Factor("plan matches specs", 1 - len(bad) / checked, f"{checked - len(bad)} of {checked} statuses agree", bad)


def factor_freshness(root: Path, plan: Dict[str, Any], now: Optional[datetime.date] = None) -> Factor:
    active = [r for r in plan["rows"] if r["status"].lower().startswith("in progress")]
    if not active:
        return Factor("in-progress work is moving", None, "nothing is marked In progress")
    if _git(root, "rev-parse", "--is-inside-work-tree") is None:
        return Factor("in-progress work is moving", None, "not a git repository")
    stale, today = [], now or datetime.date.today()
    for r in active:
        out = _git(root, "log", "-1", "--format=%cs", f"--grep={r['id']}")
        if not out or not out.strip():
            stale.append({"item": f"{r['id']}: no commits mention it", "fix": "commit with the story id or update the row"})
            continue
        age = (today - datetime.date.fromisoformat(out.strip())).days
        if age > STALE_DAYS:
            stale.append({"item": f"{r['id']}: last commit {age} days ago", "fix": "continue it, pause it or update the row"})
    return Factor("in-progress work is moving", 1 - len(stale) / len(active), f"{len(active) - len(stale)} of {len(active)} in-progress stories had a commit in {STALE_DAYS} days", stale)


def factor_evidence(root: Path) -> Factor:
    ledgers = sorted((root / ev.EVIDENCE_DIR).glob("DEV-*.jsonl")) if (root / ev.EVIDENCE_DIR).is_dir() else []
    if not ledgers:
        return Factor("evidence is proven", None, "no evidence ledgers recorded")
    stories = [l.stem for l in ledgers]
    open_ = []
    for s in stories:
        try:
            if not ev.status(root, s)["complete"]:
                open_.append({"item": s, "fix": f"agtoosa evidence status {s}"})
        except ev.EvidenceError:
            open_.append({"item": s, "fix": "its spec is missing"})
    return Factor("evidence is proven", 1 - len(open_) / len(stories), f"{len(stories) - len(open_)} of {len(stories)} stories with a ledger are fully proven", open_)


NOT_FINISHED = re.compile(r"\b(?:planned|active|in progress|proposed)\b", re.IGNORECASE)
CHILDREN = re.compile(r"^\*\*Children:\*\*\s*([^\n]+)$", re.MULTILINE)


def factor_headings(root: Path, plan: Dict[str, Any]) -> Factor:
    """Wave headings and epic statuses that still say planned or active after every story they name is finished."""
    name = "headings match the work"
    if not plan["present"]:
        return Factor(name, None, "docs/Master-Plan.md not found")
    done = {sid for sid, story in plan_sync.collect(root).items() if story["status"] == "done"}
    queued = {r["id"] for r in plan["rows"] if r["queued"]}
    text = (root / "docs" / "Master-Plan.md").read_text(encoding="utf-8")
    parts = []  # (where, the words that state progress, the stories covered)
    for block in re.split(r"^(?=#{2,3} )", text, flags=re.MULTILINE):
        heading, _, body = block.partition("\n")
        if re.match(r"^### Wave\s+\d+", heading, re.IGNORECASE):
            parts.append((f"docs/Master-Plan.md '{heading.lstrip('# ').strip()}'", " ".join(re.findall(r"\(([^)]*)\)", heading)), body))
    for path in sorted((root / "docs" / "specs").glob("epic-*.md")):
        epic = path.read_text(encoding="utf-8")
        children = CHILDREN.search(epic)
        if children:
            parts.append((f"docs/specs/{path.name}", plan_sync.spec_status(epic), children.group(1)))
    checked, stale = 0, []
    for where, words, covers in parts:
        ids = set(plan_sync._extract_ids(covers))
        if not ids:
            continue
        checked += 1
        if NOT_FINISHED.search(words) and ids <= done and not ids & queued:
            stale.append({"item": f"{where} still says '{words.strip()[:80]}', but every story it names is done",
                          "fix": "change it to delivered, with the date"})
    if not checked:
        return Factor(name, None, "no wave or epic names its stories")
    return Factor(name, 1 - len(stale) / checked, f"{checked - len(stale)} of {checked} headings are up to date", stale)


def factor_cycles(root: Path) -> Factor:
    """Dependencies between open stories must have an order; a loop stops scheduling and the weekday digest."""
    name = "dependencies have no loops"
    if not (root / planning.PLAN).is_file():
        return Factor(name, None, f"no {planning.PLAN.as_posix()}")
    try:
        planning.order(planning.load(root))
    except planning.PlanError as exc:
        return Factor(name, 0.0, str(exc), [{"item": str(exc), "fix": "correct the Dependencies section of one of these specs, then run `agtoosa plan sync`"}])
    return Factor(name, 1.0, "every open story can be scheduled")


def factor_versions(root: Path) -> Factor:
    """Every open story belongs to an unreleased version large enough for its change (DEV-343)."""
    name = "stories have a release"
    try:
        if release_plan.rule(root) is None:
            return Factor(name, None, "no versioning rule; set one with `agtoosa release rule`")
        waiting = [s for s in release_plan.stories(root).values() if not s["done"] and not s["parked"]]
        gaps = release_plan.problems(root)
    except release_plan.ReleaseError as exc:
        return Factor(name, 0.0, str(exc), [{"item": str(exc), "fix": "agtoosa release rule"}])
    if not waiting:
        return Factor(name, None, "no open stories")
    return Factor(name, 1 - len(gaps) / len(waiting), f"{len(waiting) - len(gaps)} of {len(waiting)} open stories have a version that fits",
                  [{"item": g["item"], "fix": g["fix"]} for g in gaps])


def health(root: Path) -> Dict[str, Any]:
    plan = parse_plan(root)
    factors = [factor_parse(plan), factor_links(root, plan), factor_orphans(root, plan), factor_untracked_rows(root, plan),
               factor_consistency(root, plan), factor_headings(root, plan), factor_cycles(root), factor_freshness(root, plan), factor_evidence(root), factor_versions(root)]
    known = [f.value for f in factors if f.value is not None]
    score = round(100 * sum(known) / len(known)) if known else None
    if known and min(known) < 1.0:
        score = min(score, 99)  # rounding must not hide a failed check
    return {"score": score, "known_factors": len(known), "unknown_factors": [f.name for f in factors if f.value is None],
            "factors": [f.to_dict() for f in factors], "stories": len(plan["rows"])}


def git_summary(root: Path, days: int = STALE_DAYS) -> Dict[str, Any]:
    out = _git(root, "log", f"--since={days} days ago", "--format=%cs%x1f%s")
    if out is None:
        return {"available": False, "stories": {}}
    stories: Dict[str, Dict[str, Any]] = {}
    for line in out.splitlines():
        day, _, subject = line.partition("\x1f")
        for sid in set(STORY.findall(subject)):
            e = stories.setdefault(sid, {"commits": 0, "last": day})
            e["commits"] += 1
            e["last"] = max(e["last"], day)
    return {"available": True, "days": days, "stories": dict(sorted(stories.items()))}


def dashboard_html(report: Dict[str, Any], git: Dict[str, Any]) -> str:
    esc = html.escape
    score = "unknown" if report["score"] is None else f"{report['score']}"
    rows = []
    for f in report["factors"]:
        val = "unknown" if not f["known"] else f"{round(f['value'] * 100)}%"
        items = "".join(f"<li>{esc(i['item'])}<br><em>{esc(i['fix'])}</em></li>" for i in f["items"])
        rows.append(f"<section><h3>{esc(f['name'])}: {val}</h3><p>{esc(f['detail'])}</p>" + (f"<ul>{items}</ul>" if items else "") + "</section>")
    commits = "".join(f"<tr><td>{esc(s)}</td><td>{e['commits']}</td><td>{esc(e['last'])}</td></tr>" for s, e in git["stories"].items())
    return ("<!doctype html><meta charset=utf-8><title>AgToosa plan health</title>"
            "<style>body{font:15px system-ui;max-width:48rem;margin:2rem auto;padding:0 1rem}"
            "section{border-left:4px solid #888;padding:.2rem .8rem;margin:.8rem 0}em{color:#555}"
            "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.2rem .6rem}</style>"
            f"<h1>Plan health: {esc(score)}</h1><p>{report['stories']} stories. Unknown factors are not counted: "
            f"{esc(', '.join(report['unknown_factors']) or 'none')}.</p>" + "".join(rows)
            + (f"<h2>Commits in the last {git.get('days')} days</h2><table><tr><th>Story</th><th>Commits</th><th>Last</th></tr>{commits}</table>"
               if git["available"] and commits else "<p>No git activity to show.</p>"))
