"""GitHub upkeep for one repository: labels, settings and merged branches (DEV-338).

``*_plan`` and ``*_drift`` functions are pure. GitHub is reached only through
``runner(argv, input_text)``, which returns ``(exit_code, stdout)``, as in ``issue_sync``.
Labels are never deleted, settings are never changed, and a branch is deleted only when its merged
pull request, its last commit and its protection were all read back as expected.
"""

import datetime
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from agtoosa.core import untrusted
from agtoosa.workflow.issue_sync import Runner

LABELS = Path("docs") / "github-labels.json"
SURFACE = Path("docs") / "github-surface-manifest.json"
MAX_FILE = 500_000
REPO_NAME = re.compile(r"[\w.-]+/[\w.-]+")
COLOR = re.compile(r"[0-9a-f]{6}")
BRANCH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._/-]*")
SETTINGS = ("description", "homepage", "default_branch", "visibility", "has_issues", "has_wiki", "has_projects", "has_discussions")


class UpkeepError(ValueError):
    pass


def _declared(root: Path, rel: Path) -> Dict[str, Any]:
    try:
        with (root / rel).open("rb") as fh:
            raw = fh.read(MAX_FILE + 1)
    except OSError as exc:
        raise UpkeepError(f"cannot read {rel.as_posix()}; it lists what the repository should have (see docs/operations.md)") from exc
    if len(raw) > MAX_FILE:
        raise UpkeepError(f"{rel.as_posix()} is larger than {MAX_FILE} bytes")
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise UpkeepError(f"{rel.as_posix()} is not valid JSON") from exc
    if not isinstance(data, dict) or data.get("version") != 1:
        raise UpkeepError(f"{rel.as_posix()} must be an object with \"version\": 1")
    return data


def repo_name(wanted: str, runner: Runner) -> str:
    """The repository to work on: the given one, else the one ``gh`` finds for this folder."""
    if not wanted:
        code, out = runner(["gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"], "")
        if code != 0:
            raise UpkeepError("could not find the GitHub repository: sign in with `gh auth login` or pass --repo owner/name")
        wanted = out.strip()
    if not REPO_NAME.fullmatch(wanted) or wanted.startswith("-"):
        raise UpkeepError("repo must look like owner/name")
    return wanted


def _read_api(runner: Runner, path: str, jq: str, what: str, pages: bool = False) -> List[Any]:
    """JSON values, one per output line."""
    code, out = runner(["gh", "api", *(["--paginate"] if pages else []), path, "--jq", jq], "")
    if code != 0:
        raise UpkeepError(f"could not read {what} from GitHub")
    try:
        return [json.loads(line) for line in out.splitlines() if line.strip()]
    except ValueError as exc:
        raise UpkeepError(f"GitHub returned {what} in a form this version cannot read") from exc


# --- labels ----------------------------------------------------------------------------------------

def wanted_labels(root: Path) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    seen = set()
    rows = _declared(root, LABELS).get("labels")
    if not isinstance(rows, list) or not rows:
        raise UpkeepError(f"{LABELS.as_posix()} needs a non-empty \"labels\" list")
    for row in rows:
        name = str(row.get("name") or "").strip() if isinstance(row, dict) else ""
        if not name or len(name) > 50:
            raise UpkeepError(f"{LABELS.as_posix()}: every label needs a name of at most 50 characters")
        color, text = str(row.get("color") or "").lower().lstrip("#"), str(row.get("description") or "")
        if not COLOR.fullmatch(color) or len(text) > 100:
            raise UpkeepError(f"{LABELS.as_posix()}: '{name}' needs a six-digit hex color and at most 100 characters of description")
        if name.casefold() in seen:
            raise UpkeepError(f"{LABELS.as_posix()}: '{name}' is listed twice")
        seen.add(name.casefold())
        out.append({"name": name, "color": color, "description": text})
    return out


def labels_plan(wanted: List[Dict[str, str]], have: List[Dict[str, Any]]) -> Dict[str, List[Any]]:
    """What to create and update, and the labels only GitHub has, which stay. GitHub ignores case in names."""
    now = {h["name"].casefold(): h for h in have}
    create, update = [], []
    for label in wanted:
        found = now.pop(label["name"].casefold(), None)
        if found is None:
            create.append(label)
            continue
        changed = [k for k in ("name", "color", "description")
                   if label[k] != ((found.get(k) or "").lower() if k == "color" else found.get(k) or "")]
        if changed:
            update.append({**label, "current_name": found["name"], "changed": changed})
    return {"create": create, "update": update, "kept": sorted(h["name"] for h in now.values())}


def labels_run(root: Path, repo: str, runner: Runner, write: bool = False) -> Dict[str, Any]:
    wanted = wanted_labels(root)
    have = _read_api(runner, f"repos/{repo}/labels?per_page=100", ".[] | {name, color, description}", "labels", pages=True)
    plan = labels_plan(wanted, have)
    done: List[str] = []
    if write:
        calls = [("POST", f"repos/{repo}/labels", c, c["name"]) for c in plan["create"]]
        calls += [("PATCH", f"repos/{repo}/labels/{quote(u['current_name'], safe='')}",
                   {"new_name": u["name"], "color": u["color"], "description": u["description"]}, u["name"]) for u in plan["update"]]
        for method, path, body, name in calls:
            if runner(["gh", "api", "-X", method, path, "--input", "-"], json.dumps(body))[0] != 0:
                raise UpkeepError(f"GitHub refused the label '{name}'; written before it: {', '.join(done) or 'nothing'}")
            done.append(name)
    return {"repo": repo, "applied": write, **plan, "written": done}


# --- settings --------------------------------------------------------------------------------------

def surface_drift(manifest: Dict[str, Any], live: Dict[str, Any]) -> List[Dict[str, Any]]:
    settings, topics = manifest.get("settings", {}), manifest.get("topics", [])
    if not isinstance(settings, dict) or not isinstance(topics, list) or not (settings or topics):
        raise UpkeepError(f"{SURFACE.as_posix()} needs \"settings\" (an object) or \"topics\" (a list)")
    unknown = sorted(set(settings) - set(SETTINGS))
    if unknown:
        raise UpkeepError(f"{SURFACE.as_posix()}: unknown setting(s) {', '.join(unknown)}; known: {', '.join(SETTINGS)}")
    drift = [{"setting": key, "wanted": value, "found": live.get(key)} for key, value in settings.items()
             if (live.get(key) or "" if isinstance(value, str) else live.get(key)) != value]
    missing = sorted({str(t) for t in topics} - set(live.get("topics") or []))
    if missing:
        drift.append({"setting": "topics", "wanted": missing, "found": "missing"})
    return drift


def surface_run(root: Path, repo: str, runner: Runner) -> Dict[str, Any]:
    manifest = _declared(root, SURFACE)
    found = _read_api(runner, f"repos/{repo}", "{" + ", ".join(SETTINGS + ("topics",)) + "}", "the repository settings")
    if len(found) != 1 or not isinstance(found[0], dict):
        raise UpkeepError("GitHub returned no repository settings")
    return {"repo": repo, "drift": surface_drift(manifest, found[0])}


# --- branches --------------------------------------------------------------------------------------

def _day(stamp: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None


def branches_plan(default: str, branches: List[Dict[str, Any]], pulls: List[Dict[str, Any]], days: int,
                  now: datetime.datetime) -> Dict[str, List[Dict[str, Any]]]:
    """Branches to delete, and merged ones that stay with the reason.

    Merged means a pull request from this branch into the default branch was merged and the branch
    still ends at the commit that was merged. Later commits make it unfinished work again.
    """
    merged: Dict[str, Dict[str, Any]] = {}
    busy = set()
    for pull in pulls:
        if pull.get("state") == "open":
            busy |= {pull.get("base")} | ({pull.get("head")} if pull.get("own") else set())
        elif pull.get("own") and pull.get("merged_at") and pull.get("base") == default:
            best = merged.get(pull["head"])
            if best is None or str(pull["merged_at"]) > str(best["merged_at"]):
                merged[pull["head"]] = pull
    delete, kept = [], []
    for branch in sorted(branches, key=lambda b: b["name"]):
        name, pull = branch["name"], merged.get(branch["name"])
        if name == default or pull is None:
            continue
        when = _day(pull["merged_at"])
        row = {"name": untrusted.sanitize(name, 255), "sha": branch.get("sha"), "pull": pull.get("number"), "merged_at": pull["merged_at"]}
        if branch.get("protected") is not False:
            why = "protected"
        elif not BRANCH.fullmatch(name) or ".." in name:
            why = "unusual name, delete it by hand"
        elif name in busy:
            why = "used by an open pull request"
        elif not branch.get("sha") or branch["sha"] != pull.get("sha"):
            why = "has commits after the merge"
        elif when is None or now - when < datetime.timedelta(days=days):
            why = f"merged less than {days} days ago"
        else:
            delete.append(row)
            continue
        kept.append({**row, "reason": why})
    return {"delete": delete, "kept": kept}


def branches_run(repo: str, runner: Runner, days: int = 30, write: bool = False,
                 now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    if days < 0:
        raise UpkeepError("--days must be 0 or more")
    info = _read_api(runner, f"repos/{repo}", "{default_branch, full_name}", "the repository")
    default = info[0].get("default_branch") if len(info) == 1 and isinstance(info[0], dict) else None
    if not default:
        raise UpkeepError("GitHub did not name the default branch, so nothing is safe to delete")
    branches = _read_api(runner, f"repos/{repo}/branches?per_page=100", ".[] | {name, protected, sha: .commit.sha}", "branches", pages=True)
    pulls = _read_api(runner, f"repos/{repo}/pulls?state=all&per_page=100",
                      ".[] | {number, state, merged_at, head: .head.ref, sha: .head.sha, base: .base.ref, "
                      "own: (.head.repo != null and .head.repo.full_name == .base.repo.full_name)}", "pull requests", pages=True)
    plan = branches_plan(default, branches, pulls, days, now or datetime.datetime.now(datetime.timezone.utc))
    done: List[str] = []
    if write:
        for row in plan["delete"]:
            name = row["name"]
            try:
                again = _read_api(runner, f"repos/{repo}/branches/{name}", "{protected, sha: .commit.sha}", f"branch {name}")
                if again != [{"protected": False, "sha": row["sha"]}]:
                    raise UpkeepError(f"{name} changed while this ran")
                if runner(["gh", "api", "-X", "DELETE", f"repos/{repo}/git/refs/heads/{name}"], "")[0] != 0:
                    raise UpkeepError(f"GitHub refused to delete {name}")
            except UpkeepError as exc:
                raise UpkeepError(f"{exc}; deleted before it: {', '.join(done) or 'nothing'}") from exc
            done.append(name)
    return {"repo": repo, "default": default, "days": days, "applied": write, **plan, "deleted": done}
