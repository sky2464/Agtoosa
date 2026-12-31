"""Status report from the plan and git history, no model (DEV-256)."""

import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import planning as pl

STORY = re.compile(r"\bDEV-\d{3,}[a-z]?\b")
REF = re.compile(r"^[\w./~^@{}-]{1,100}$")


def _git(root: Path, *args: str) -> str:
    try:
        p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout if p.returncode == 0 else ""


def commits_since(root: Path, since: str) -> Dict[str, List[str]]:
    """story id -> short shas whose message names it, within the range."""
    if not REF.match(since) or since.startswith("-"):
        raise pl.PlanError("since must be a date like 2026-12-01 or a git ref")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", since):
        out = _git(root, "log", f"--since={since}", "--format=%h%x09%B%x1e")
    else:
        out = _git(root, "log", f"{since}..HEAD", "--format=%h%x09%B%x1e")
    found: Dict[str, List[str]] = {}
    for rec in out.split("\x1e"):
        rec = rec.strip()
        if not rec:
            continue
        sha, _, body = rec.partition("\t")
        for sid in sorted(set(STORY.findall(body))):
            found.setdefault(sid, []).append(sha)
    return found


def added_specs(root: Path, since: str) -> List[str]:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", since):
        out = _git(root, "log", f"--since={since}", "--diff-filter=A", "--name-only", "--format=", "--", "docs/specs")
    else:
        out = _git(root, "log", f"{since}..HEAD", "--diff-filter=A", "--name-only", "--format=", "--", "docs/specs")
    return sorted({m.group(0) for line in out.splitlines() for m in [STORY.search(line)] if m})


def build(root: Path, since: str) -> Dict[str, Any]:
    plan = pl.load(root)
    stories = plan["stories"]
    evidence = commits_since(root, since)
    new_specs = set(added_specs(root, since))

    def cite(sid: str) -> str:
        shas = evidence.get(sid)
        return "commit " + ", ".join(shas[:3]) if shas else "docs/plan/plan.json"

    report: Dict[str, Any] = {"since": since, "finished": [], "in_progress": [], "blocked": [], "newly_added": [], "next": [], "unknown": []}
    for sid in sorted(stories):
        s = stories[sid]
        status = s.get("status", "backlog")
        item = {"story": sid, "title": s.get("title", ""), "source": cite(sid)}
        open_deps = [d for d in s.get("depends_on", []) if stories[d].get("status") != "done"]
        if status == "done":
            if sid in evidence:
                report["finished"].append(item)
            else:
                report["unknown"].append(dict(item, note="marked done but no commit in range names it"))
        elif status == "in_progress":
            report["in_progress"].append(item)
        elif status == "blocked" or open_deps:
            report["blocked"].append(dict(item, note=("waiting on " + ", ".join(open_deps)) if open_deps else "marked blocked"))
        elif status in ("ready", "backlog"):
            report["next"].append(item)
        if sid in new_specs:
            report["newly_added"].append(dict(item, source=f"docs/specs added since {since}"))
    report["next"] = report["next"][:5]
    return report


def markdown(report: Dict[str, Any]) -> str:
    titles = [("finished", "Finished"), ("in_progress", "In progress"), ("blocked", "Blocked"), ("newly_added", "Newly added"),
              ("next", "Next"), ("unknown", "Unknown (no evidence)")]
    out = [f"# Status report since {report['since']}", ""]
    for key, title in titles:
        out.append(f"## {title} ({len(report[key])})")
        for i in report[key]:
            note = f" — {i['note']}" if i.get("note") else ""
            out.append(f"- {i['story']} {i['title']}{note} _(source: {i['source']})_")
        if not report[key]:
            out.append("- none")
        out.append("")
    return "\n".join(out)
