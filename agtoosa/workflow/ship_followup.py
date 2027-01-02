"""What is left after shipping: failed checks, an unpublished version, an old Homebrew formula (DEV-431).

One pass of read-only ``gh`` calls, each with a time limit; nothing is polled, saved or changed. Text from GitHub is
shown as data only: unprintable characters are removed, its length is limited and secrets are redacted.
"""

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from agtoosa.core import versioning as vr
from agtoosa.core.security import redact_secrets
from agtoosa.workflow import release_plan
from agtoosa.workflow.issue_sync import Runner

CALL_SECONDS = 10
MAX_NAMES = 10
NO_GH, TOO_SLOW = 127, 124
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
BRANCH = re.compile(r"[A-Za-z0-9_.][A-Za-z0-9_./-]*")
FAILED = {"FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE"}
PASSED = {"SUCCESS", "NEUTRAL", "SKIPPED"}


class _Unread(Exception):
    """One GitHub read that gave no usable answer."""


def github_runner(root: Path) -> Runner:
    """Runs one ``gh`` command without a shell and returns (exit code, output, or the error text when it failed)."""
    env = {**os.environ, "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1", "NO_COLOR": "1"}

    def call(argv: List[str], text: str) -> Tuple[int, str]:
        try:
            res = subprocess.run(argv, input=text, text=True, encoding="utf-8", errors="replace", capture_output=True,
                                 timeout=CALL_SECONDS, cwd=root, env=env)
        except FileNotFoundError:
            return NO_GH, ""
        except subprocess.TimeoutExpired:
            return TOO_SLOW, ""
        return res.returncode, res.stdout if res.returncode == 0 else res.stderr
    return call


def _shown(text: Any, limit: int = 80) -> str:
    words = " ".join(redact_secrets(str(text)).split())
    return "".join(c for c in words if c.isprintable())[:limit]


def _ask(runner: Runner, argv: List[str], what: str) -> str:
    code, out = runner(["gh", *argv], "")
    if code == 0:
        return out
    if code == NO_GH:
        raise _Unread("the GitHub command line tool `gh` is not installed")
    if code == TOO_SLOW:
        raise _Unread(f"GitHub did not answer within {CALL_SECONDS} seconds when asked for {what}")
    raise _Unread(f"could not read {what}: {_shown(out, 160) or 'check `gh auth status` and the network'}")


def _ask_json(runner: Runner, argv: List[str], what: str, kind: type) -> Any:
    try:
        value = json.loads(_ask(runner, argv, what))
    except ValueError:
        value = None
    if not isinstance(value, kind):
        raise _Unread(f"GitHub returned {what} in a form this version cannot read")
    return value


def _pull_request(runner: Runner, branch: str, default: str) -> Dict[str, Any]:
    nothing = {"state": "none", "number": None, "failed": [], "waiting": []}
    if not branch or branch == default:
        return nothing
    try:
        pr = _ask_json(runner, ["pr", "view", "--json", "number,state,statusCheckRollup"], "the pull request", dict)
    except _Unread as exc:
        if "no pull requests found" in str(exc):
            return nothing
        raise
    found = {**nothing, "number": pr["number"] if isinstance(pr.get("number"), int) else None}
    if pr.get("state") != "OPEN":
        return {**found, "state": "merged"} if pr.get("state") == "MERGED" else found
    latest: Dict[Tuple[str, str], Tuple[str, str]] = {}  # a rerun replaces the older result of the same check
    for check in pr.get("statusCheckRollup") or []:
        key = (str(check.get("workflowName") or ""), str(check.get("name") or check.get("context") or "unnamed check"))
        when = str(check.get("startedAt") or "")
        if key not in latest or when >= latest[key][0]:
            latest[key] = (when, str(check.get("conclusion") or check.get("state") or "").upper())
    found["failed"] = sorted({_shown(name) for (_, name), (_, result) in latest.items() if result in FAILED})
    found["waiting"] = sorted({_shown(name) for (_, name), (_, result) in latest.items() if result not in FAILED | PASSED})
    return {**found, "state": "failed" if found["failed"] else "waiting"}


def _main_copy(runner: Runner, repo: str, default: str, name: str) -> str:
    return _ask(runner, ["api", "-H", "Accept: application/vnd.github.raw+json", f"repos/{repo}/contents/{name}?ref={default}"],
                f"{name} on {default}")


def _release_workflows(root: Path) -> List[str]:
    names = []
    for path in sorted((root / ".github" / "workflows").glob("*release*.y*ml")):
        match = re.search(r"(?m)^name:\s*(.+?)\s*$", path.read_text(encoding="utf-8", errors="replace"))
        names.append(match.group(1).strip("\"'") if match else f".github/workflows/{path.name}")
    return names


def _release(root: Path, runner: Runner, repo: str, default: str) -> Dict[str, Any]:
    """The version on the default branch against the published releases."""
    local = release_plan.manifests(root)
    rows = _ask_json(runner, ["release", "list", "--exclude-drafts", "--limit", "30", "--json",
                              "tagName,isLatest,publishedAt"], "the releases", list)
    published = [(vr.read_version(tag), bool(r.get("isLatest")), str(r.get("publishedAt") or ""))
                 for r in rows for tag in [str(r.get("tagName") or "").removeprefix("v")] if vr.looks_like_version(tag)]
    newest = next((p for p in published if p[1]), max(published, key=lambda p: p[0].order, default=None))
    result: Dict[str, Any] = {"state": "none", "version": None, "latest": str(newest[0]) if newest else None}
    workflows = _release_workflows(root)
    if not local or not (newest or workflows):
        return result  # this project does not publish releases
    name = next(iter(local))
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_text(_main_copy(runner, repo, default, name), encoding="utf-8")
        version = release_plan.manifests(Path(folder)).get(name)
    if version is None:
        raise _Unread(f"{name} on {default} names no version")
    result["version"] = str(version)
    if version in [p[0] for p in published] or (newest and version.order <= newest[0].order):
        return {**result, "state": "published"}
    runs = []
    if workflows:
        since = newest[2] if newest else ""
        runs = [r for r in _ask_json(runner, ["run", "list", "--limit", "100", "--json",
                                              "workflowName,status,conclusion,event,createdAt"], "the release runs", list)
                if r.get("workflowName") in workflows and r.get("event") != "pull_request" and str(r.get("createdAt") or "") > since]
    result["running"] = any(r.get("status") != "completed" for r in runs)
    failed = any(str(r.get("conclusion") or "").upper() in FAILED for r in runs)
    return {**result, "state": "failed" if failed and not result["running"] else "pending"}


def _homebrew(root: Path, runner: Runner, repo: str, default: str, latest: Optional[str]) -> Dict[str, Any]:
    result: Dict[str, Any] = {"state": "none", "version": None, "latest": latest}
    formulas = [p for p in sorted((root / "Formula").glob("*.rb")) if BRANCH.fullmatch(p.name)]
    if not formulas or latest is None:
        return result

    def version_in(text: str) -> Optional[Any]:
        match = re.search(r'(?m)^\s*version\s+"([^"]+)"', text)
        return vr.read_version(match.group(1)) if match and vr.looks_like_version(match.group(1)) else None

    for path in formulas:
        version = version_in(path.read_text(encoding="utf-8", errors="replace"))
        if version is not None and version.order < vr.read_version(latest).order:
            # This checkout may be older than the default branch, so its copy decides.
            version = version_in(_main_copy(runner, repo, default, f"Formula/{path.name}"))
        if version is None:
            continue
        behind = version.order < vr.read_version(latest).order
        result.update(state="behind" if behind else "current", version=str(version))
        if behind:
            break
    return result


def _findings(facts: Dict[str, Any]) -> List[Dict[str, str]]:
    pr, release, brew = facts["pull_request"], facts["release"], facts["homebrew"]
    found = []

    def report(area: str, state: str, message: str, step: str) -> None:
        found.append({"area": area, "state": state, "message": message, "next": step})

    def listed(names: List[str]) -> str:
        return ", ".join(names[:MAX_NAMES]) + (f" and {len(names) - MAX_NAMES} more" if len(names) > MAX_NAMES else "")

    if pr["state"] == "failed":
        report("pull request", "failed", f"Pull request {pr['number']} has failed checks: {listed(pr['failed'])}.",
               "Fix them on the same branch and push.")
    elif pr["state"] == "waiting":
        report("pull request", "waiting", f"Pull request {pr['number']} is not merged yet"
               + (f"; still running: {listed(pr['waiting'])}." if pr["waiting"] else "; no check is running."),
               "Nothing to do until the checks finish." if pr["waiting"] else "Merge it, or turn on auto-merge.")
    if release["state"] == "failed":
        report("release", "failed", f"Version {release['version']} is on the main branch, but its release workflow failed.",
               "Open the failed run on the Actions page, fix the cause and run it again.")
    elif release["state"] == "pending":
        report("release", "pending", f"Version {release['version']} is on the main branch and not published yet.",
               f"When it is published, run /ag ship --finish v{release['version']}." if release["running"]
               else "No release run is in progress: check the results on the Actions page.")
    if brew["state"] == "behind":
        report("homebrew", "behind", f"Homebrew is at {brew['version']}, behind the latest release {brew['latest']}.",
               f"Run /ag ship --finish v{brew['latest']}.")
    return found


def follow_up(root: Path, runner: Optional[Runner] = None) -> Dict[str, Any]:
    """The state of the pull request, the release and Homebrew, and a finding for each unfinished one."""
    root = Path(root)
    runner = runner or github_runner(root)
    unknown: Dict[str, Any] = {"state": "unknown"}
    facts: Dict[str, Any] = {"repository": None, "pull_request": unknown, "release": unknown, "homebrew": unknown, "unread": []}

    def read(area: str, reader: Callable[[], Dict[str, Any]]) -> None:
        try:
            facts[area] = reader()
        except _Unread as exc:
            facts["unread"].append(str(exc))
        except (AttributeError, KeyError, TypeError, ValueError, OSError):
            facts["unread"].append(f"could not understand the answer about the {area.replace('_', ' ')}")

    try:
        home = _ask_json(runner, ["repo", "view", "--json", "nameWithOwner,defaultBranchRef"], "the repository", dict)
        repo, default = str(home.get("nameWithOwner")), str((home.get("defaultBranchRef") or {}).get("name"))
        if not REPO.fullmatch(repo) or not BRANCH.fullmatch(default):
            raise _Unread("GitHub returned the repository in a form this version cannot read")
    except _Unread as exc:
        facts["unread"].append(str(exc))
        return {**facts, "findings": []}
    facts["repository"] = repo
    here = subprocess.run(["git", "-C", str(root), "branch", "--show-current"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    read("pull_request", lambda: _pull_request(runner, here.stdout.strip(), default))
    read("release", lambda: _release(root, runner, repo, default))
    if facts["release"]["state"] != "unknown" or not (root / "Formula").is_dir():
        read("homebrew", lambda: _homebrew(root, runner, repo, default, facts["release"].get("latest")))
    return {**facts, "findings": _findings(facts)}


def follow_up_text(facts: Dict[str, Any]) -> str:
    marks = {"failed": "❌", "behind": "⚠️", "waiting": "⏳", "pending": "⏳"}
    pr, release, brew = facts["pull_request"], facts["release"], facts["homebrew"]
    lines = [f"🚢 After shipping: {facts['repository'] or 'unknown repository'}",
             f"   Pull request: {pr['state']}" + (f" (number {pr['number']})" if pr.get("number") else ""),
             f"   Release: {release['state']}"
             + "".join(f", {label} {release[key]}" for label, key in (("main has", "version"), ("latest is", "latest")) if release.get(key)),
             f"   Homebrew: {brew['state']}" + (f", at {brew['version']}" if brew.get("version") else "")]
    for item in facts["findings"]:
        lines += [f"{marks[item['state']]} {item['message']}", f"   Next: {item['next']}"]
    lines += [f"❔ Unknown: {reason}" for reason in facts["unread"]]
    if not facts["findings"] and not facts["unread"]:
        lines.append("✅ Nothing failed or unfinished")
    return "\n".join(lines)
