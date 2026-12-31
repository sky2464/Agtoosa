"""Tie the Master-Plan to release versions (DEV-343).

Three places, one fact each:

* the constitution's ``## Versioning`` section holds the numbering rule;
* each spec's ``**Target version:**`` line says which release the story, with all its tasks, belongs to;
* the Master-Plan's ``## Releases`` table lists the versions and whether each is released. Its story column is
  written from the specs.

Nothing here tags, pushes or publishes.
"""

import datetime
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from agtoosa.core import safe_write
from agtoosa.core import versioning as vr
from agtoosa.core.story_ids import story_order
from agtoosa.core.versioning import Version, VersionError
from agtoosa.workflow import constitution, plan_sync
from agtoosa.workflow.release_transaction import ReleaseTransaction, shipping

PLAN = Path("docs") / "Master-Plan.md"
CHANGELOG = Path("CHANGELOG.md")
START, END = "<!-- AGTOOSA_RELEASES_START -->", "<!-- AGTOOSA_RELEASES_END -->"
BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
ROW = re.compile(r"^\|\s*([^|\s]+)\s*\|\s*(Planned|Released)\s*\|\s*([^|]*?)\s*\|", re.MULTILINE)
QUEUE = re.compile(r"^## Next Development Queue", re.MULTILINE)
TARGET_LINE = re.compile(r"^>[ \t]*\*\*Target version:\*\*[ \t]*([^\n]*?)[ \t]*$", re.MULTILINE)
CHANGE_LINE = re.compile(r"^>[ \t]*\*\*Change:\*\*[ \t]*(\w+)", re.MULTILINE)
STATUS_LINE = re.compile(r"^>[ \t]*\*\*Status:\*\*[^\n]*$", re.MULTILINE)
TITLE = re.compile(r"^# DEV-\d+[a-z]?: (.+)$", re.MULTILINE)
TASK = re.compile(r"^- \[([ xX])\] ", re.MULTILINE)
DATED = re.compile(r"^## \[?v?(\d[^\s\]]*)\]? - (\d{4}-\d{2}-\d{2})", re.MULTILINE)
SPEC_NAME = re.compile(r"^spec-(DEV-\d+[a-z]?)\b")
FIX = re.compile(r"\b(?:fix(?:es|ed)?|bugs?|typos?|crash(?:es)?|regression|hotfix|patch)\b", re.IGNORECASE)
BREAKING = re.compile(r"\b(?:breaking change|backwards?[- ]incompatible|not backwards?[- ]compatible|breaks existing)\b", re.IGNORECASE)
NEGATED = re.compile(r"\b(?:no|not a|without(?: a)?|never a|isn't a|non-?)\s*$", re.IGNORECASE)
UNRELEASED = "## Unreleased"
DEFAULT_STAGES = vr.STAGES
__benchmark_args__ = {"_archived_ids": ("spec-DEV-010-fix.md\nspec-DEV-359-queue.md\nREADME.md\n",)}


class ReleaseError(ValueError):
    pass


def _version(text: str) -> Version:
    try:
        return vr.read_version(text)
    except VersionError as exc:
        raise ReleaseError(str(exc)) from exc


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


# ---- what is released, and the numbering rule ---------------------------------------------------

def _tagged(root: Path) -> List[Version]:
    try:
        res = subprocess.run(["git", "-C", str(root), "tag", "--list"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return []
    names = res.stdout.splitlines() if res.returncode == 0 else []
    return [vr.read_version(n) for n in names if "." in n and vr.looks_like_version(n)]


def _archived_ids(listing: str) -> set[str]:
    """Only archived specs, not planned work or mentions in the changelog, prove delivery."""
    return {m.group(1) for name in listing.splitlines()
            if (m := re.fullmatch(r"spec-(DEV-\d+[a-z]?)(?:-.+)?\.md", name))}


def early_deliveries(root: Path, everything: Dict[str, Dict[str, Any]]) -> List[Dict[str, str]]:
    """Find the earliest local release tag containing each story before its target."""
    targets = {sid: story["target"] for sid, story in everything.items() if story["target"]}
    found = []
    try:
        tags = subprocess.run(["git", "-C", str(root), "tag", "--list"], check=True,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        versions = [(vr.read_version(tag), tag) for tag in tags.stdout.splitlines()
                    if "." in tag and vr.looks_like_version(tag)]
        for version, tag in sorted(versions, key=lambda pair: pair[0].order):
            candidates = {sid for sid, target in targets.items() if version.order < target.order}
            if not candidates:
                break
            tree = subprocess.run(["git", "-C", str(root), "ls-tree", "--name-only",
                                   f"refs/tags/{tag}:docs/archive/specs"], capture_output=True,
                                  text=True, encoding="utf-8", errors="replace")
            if tree.returncode:
                continue  # older projects may not yet have an archive
            for sid in sorted(candidates & _archived_ids(tree.stdout)):
                target = targets.pop(sid)
                found.append({"story": sid, "tag": tag, "target": str(target),
                              "item": f"{sid} shipped early in {tag}, assigned to {target}",
                              "fix": "reconcile the release records without moving the tag"})
    except (OSError, subprocess.CalledProcessError):
        pass  # a workspace without Git can still display its plan
    return found


def manifests(root: Path) -> Dict[str, Version]:
    """The version each package file at the project root declares."""
    found: Dict[str, Version] = {}
    for name in ("pyproject.toml", "Cargo.toml"):
        section = re.search(r"(?ms)^\[(?:project|tool\.poetry|package)\]\s*$(.*?)(?=^\[|\Z)", _text(root / name))
        match = re.search(r'(?m)^version\s*=\s*["\']([^"\']+)["\']', section.group(1)) if section else None
        if match and vr.looks_like_version(match.group(1)):
            found[name] = vr.read_version(match.group(1))
    for name in ("package.json", "extension/package.json", ".claude-plugin/plugin.json",
                 ".codex-plugin/plugin.json", "gemini-extension.json"):
        try:
            value = json.loads(_text(root / name) or "{}")
        except ValueError:
            continue
        declared = value.get("version") if isinstance(value, dict) else None
        if isinstance(declared, str) and vr.looks_like_version(declared):
            found[name] = vr.read_version(declared)
    package = "agtoosa/__init__.py"
    match = re.search(r"""(?m)^__version__\s*=\s*["']([^"']+)["']""", _text(root / package))
    if match and vr.looks_like_version(match.group(1)):
        found[package] = vr.read_version(match.group(1))
    return found


def table(root: Path) -> List[Dict[str, Any]]:
    """The versions the Master-Plan lists, lowest first."""
    block = BLOCK.search(_text(root / PLAN))
    rows = []
    for name, status, day in ROW.findall(block.group(0)) if block else []:
        if vr.looks_like_version(name):
            version = vr.read_version(name)
            dated = _release_day(root, version)  # a changelog dated by hand counts as released too
            rows.append({"version": version, "released": status == "Released" or bool(dated), "date": day.strip("— ") or dated})
    return sorted(rows, key=lambda r: r["version"].order)


def current(root: Path) -> Optional[Version]:
    """The highest released version. Git tags count only while the plan and the changelog name none."""
    done = [r["version"] for r in table(root) if r["released"]]
    done += [vr.read_version(v) for v, _ in DATED.findall(_text(root / CHANGELOG)) if vr.looks_like_version(v)]
    return max(done or _tagged(root), key=lambda v: v.order, default=None)


def planned(root: Path) -> List[Version]:
    return [r["version"] for r in table(root) if not r["released"]]


def rule(root: Path) -> Optional[Dict[str, Any]]:
    """The numbering rule from the constitution, or None when nobody has chosen one."""
    values = constitution.versioning(root)
    if not values:
        return None
    stages = [s.strip().lower() for s in values.get("stages", "").split(",") if s.strip().lower() not in ("", "none")]
    before = (values.get("before 1.0") or "patch").split()[0].lower()
    unknown = [s for s in stages if s not in vr.STAGES]
    if unknown or before not in vr.BEFORE_ONE:
        raise ReleaseError(f"{constitution.PATH} has a versioning rule that cannot be read: "
                           + (f"unknown stage '{unknown[0]}'" if unknown else f"'Before 1.0: {before}' is not patch or minor"))
    return {"first": str(_version(values.get("first version") or "0.1.0")), "stages": stages, "before_one": before}


def suggest_rule(root: Path) -> Dict[str, Any]:
    """Defaults that fit what the project already does."""
    now = current(root)
    declared = max(manifests(root).values(), key=lambda v: v.order, default=None)
    before = "patch" if now and (now.major, now.minor) == (0, 0) else "minor"
    if now:
        first = vr.smallest_for(now, "feature", before)
    else:
        first = declared if declared and declared.order > (0, 0, 0, 3, -1) else Version(0, 1, 0)
    return {"current": str(now) if now else None, "first": str(first), "stages": list(DEFAULT_STAGES), "before_one": before}


def choose_rule(root: Path, first: str = "", stages: Optional[Sequence[str]] = None, before_one: str = "") -> Dict[str, Any]:
    """Write the numbering rule to the constitution and start the Releases table. Omitted parts keep their value."""
    old = rule(root) or suggest_rule(root)
    target = _version(first or old["first"])
    chosen = [s.strip().lower() for s in (old["stages"] if stages is None else stages) if s.strip() and s.strip().lower() != "none"]
    chosen = [s for s in vr.STAGES if s in {str(_version(f"1.0.0-{c}").stage) for c in chosen}]
    before = before_one or old["before_one"]
    if before not in vr.BEFORE_ONE:
        raise ReleaseError("before 1.0, features raise 'patch' (0.0.x) or 'minor' (0.x.0)")
    now = current(root)
    if first and now and target.order <= now.order:
        raise ReleaseError(f"{target} is not after the released version {now}")
    if target.stage and target.stage not in chosen:
        raise ReleaseError(f"{target} uses the stage '{target.stage}', which is not in the chosen stages")
    constitution.set_versioning(root, {"First version": str(target), "Stages": ", ".join(chosen) or "none", "Before 1.0": before})
    rows = table(root)
    if now and not any(r["version"] == now for r in rows):
        rows.append({"version": now, "released": True, "date": _release_day(root, now)})
    listed = any(r["version"] == target for r in rows) or (not first and any(not r["released"] for r in rows))
    if target.order > (now.order if now else (-1,)) and not listed:
        rows.append({"version": target, "released": False, "date": ""})
    _write_table(root, rows)
    return {**(rule(root) or {}), "current": str(now) if now else None, "planned": [str(v) for v in planned(root)]}


def _release_day(root: Path, version: Version) -> str:
    return next((d for v, d in DATED.findall(_text(root / CHANGELOG)) if vr.looks_like_version(v) and vr.read_version(v) == version), "")


# ---- stories ------------------------------------------------------------------------------------

def change_size(text: str) -> Dict[str, str]:
    """How large a story's change is, and why. The spec's ``**Change:**`` line wins over the guess from its words."""
    stated = CHANGE_LINE.search(text)
    if stated and stated.group(1).lower() in vr.CHANGES:
        return {"change": stated.group(1).lower(), "why": "the spec says so"}
    title = TITLE.search(text)
    goal = re.search(r"^- (?:\*\*)?Outcome:(?:\*\*)?\s*(.+)$", text, re.MULTILINE)
    words = " ".join(m.group(1) for m in (title, goal) if m)
    for match in BREAKING.finditer(words):
        if not NEGATED.search(words[:match.start()]):
            return {"change": "breaking", "why": f"its goal says '{match.group(0)}'"}
    fix = FIX.search(title.group(1)) if title else None
    if fix:
        return {"change": "fix", "why": f"its title says '{fix.group(0)}'"}
    return {"change": "feature", "why": "nothing marks it as a fix or a breaking change"}


def stories(root: Path) -> Dict[str, Dict[str, Any]]:
    """Every story spec with its target version, size and task progress."""
    out: Dict[str, Dict[str, Any]] = {}
    for folder, archived in ((root / "docs" / "archive" / "specs", True), (root / "docs" / "specs", False)):
        for path in sorted(folder.glob("spec-DEV-*.md")) if folder.is_dir() else []:
            name, text = SPEC_NAME.match(path.name), _text(path)
            if not name:
                continue
            title, target = TITLE.search(text), TARGET_LINE.search(text)
            boxes = TASK.findall(text)
            left = boxes.count(" ")
            raw = target.group(1) if target else ""
            out[name.group(1)] = {
                "id": name.group(1), "title": title.group(1).strip() if title else "", "path": path,
                "raw_target": raw, "target": vr.read_version(raw) if vr.looks_like_version(raw) else None,
                "tasks": len(boxes), "tasks_done": len(boxes) - left, "archived": archived,
                "done": archived or (not left and plan_sync.normalize_status(plan_sync.spec_status(text)) == "done"),
                "parked": plan_sync.spec_status(text).lower().startswith(("parked", "deferred", "backlog")), **change_size(text)}
    return out


def _in_version(all_stories: Dict[str, Dict[str, Any]], version: Version) -> List[Dict[str, Any]]:
    return sorted((s for s in all_stories.values() if s["target"] == version), key=lambda s: story_order(s["id"]))


def set_header(text: str, label: str, value: str) -> str:
    """Set one ``> **Label:** value`` line in a spec header, after the status line when it is new."""
    line = f"> **{label}:** {value}  "
    pattern = re.compile(rf"^>[ \t]*\*\*{re.escape(label)}:\*\*[^\n]*$", re.MULTILINE)
    if pattern.search(text):
        return pattern.sub(lambda _: line, text, count=1)
    status = STATUS_LINE.search(text)
    if status:
        return text[:status.end()].rstrip(" ") + "  \n" + line + text[status.end():]
    head, _, rest = text.partition("\n")
    return f"{head}\n\n{line}\n{rest}"


def _assign(root: Path, story: Dict[str, Any], version: Version) -> None:
    if story["done"]:
        raise ReleaseError(f"{story['id']} is finished, so its version cannot change")
    text = story["path"].read_text(encoding="utf-8")
    safe_write.write(story["path"], set_header(text, "Target version", str(version)), root=root, label="release plan")


# ---- the Releases table -------------------------------------------------------------------------

def _released_members(text: str) -> Dict[str, List[str]]:
    """Preserve historical release IDs even when the source spec predates version metadata."""
    block = BLOCK.search(text)
    members: Dict[str, List[str]] = {}
    for line in block.group().splitlines() if block else []:
        row = ROW.match(line)
        if row and row.group(2) == "Released" and vr.looks_like_version(row.group(1)):
            version = str(vr.read_version(row.group(1)))
            members.setdefault(version, []).extend(re.findall(r"\bDEV-\d+[a-z]?\b", line))
    return members


def render_table(root: Path, rows: List[Dict[str, Any]], text: str, shipped: str = "") -> str:
    """Render against staged plan text, including the story about to be archived."""
    everything = stories(root)
    if shipped in everything:
        everything[shipped]["done"] = True
    history = _released_members(text)
    lines = [START, "| Version | Status | Released on | Progress | Stories |", "|---|---|---|---|---|"]
    for row in sorted(rows, key=lambda r: r["version"].order):
        inside = _in_version(everything, row["version"])
        historical = [sid for sid in history.get(str(row["version"]), [])
                      if not everything.get(sid, {}).get("target")]
        ids = sorted({s["id"] for s in inside} | set(historical))
        done = sum(1 for s in inside if s["done"]) + len(set(historical))
        lines.append(f"| {row['version']} | {'Released' if row['released'] else 'Planned'} | {row['date'] or '—'} | "
                     f"{f'{done} of {len(ids)} stories done' if ids else '—'} | {', '.join(ids) or '—'} |")
    block = "\n".join(lines + [END])
    if BLOCK.search(text):
        new = BLOCK.sub(lambda _: block, text, count=1)
    else:
        section = ("## Releases\n\nWritten by `agtoosa release` from the specs' target versions. "
                   f"The numbering rule is in [the constitution](constitution.md).\n\n{block}\n")
        queue = QUEUE.search(text)
        new = (text[:queue.start()] + section + "\n" + text[queue.start():]) if queue else text.rstrip("\n") + "\n\n" + section
    return new


def _write_table(root: Path, rows: List[Dict[str, Any]]) -> None:
    path = root / PLAN
    text = _text(path) or "# Master Plan\n"
    new = render_table(root, rows, text)
    if new != text or not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        safe_write.write(path, new, root=root, label="release table")


def refresh_table(root: Path) -> None:
    """Bring the story column up to date. Does nothing in a project without a Releases table."""
    rows = table(root)
    if rows:
        _write_table(root, rows)


# ---- choosing versions --------------------------------------------------------------------------

def _need_rule(root: Path) -> Dict[str, Any]:
    found = rule(root)
    if found is None:
        raise ReleaseError("no versioning rule yet: ask the person for the first version, then run `agtoosa release rule --first <version>`")
    return found


def propose(root: Path, only: Sequence[str] = (), step: str = "", stage: str = "", change: str = "") -> Dict[str, Any]:
    """The next version after the released one, sized by the largest open change."""
    rules, now = _need_rule(root), current(root)
    everything = stories(root)
    missing = [i for i in only if i not in everything]
    if missing:
        raise ReleaseError(f"no spec found for {', '.join(missing)}")
    waiting = [s for s in everything.values() if (s["id"] in only if only else not s["done"] and not s["parked"])]
    largest = change or max((s["change"] for s in waiting), key=vr.CHANGES.index, default="feature")
    because = [f"{s['id']} is a {s['change']} ({s['why']})" for s in waiting if s["change"] == largest][:3]
    try:
        if now is None:
            target, step = vr.read_version(rules["first"]), step or "first"
        else:
            step = step or vr.step_for(now, largest, rules["before_one"])
            target = vr.raise_step(now, step)
        if stage and stage not in rules["stages"]:
            raise ReleaseError(f"'{stage}' is not one of this project's stages ({', '.join(rules['stages']) or 'none'})")
        if stage:
            target = vr.with_stage(now or target.final, target, stage)
    except VersionError as exc:
        raise ReleaseError(str(exc)) from exc
    return {"version": str(target), "current": str(now) if now else None, "step": step, "change": largest, "because": because}


def _check_new(root: Path, version: Version, rules: Dict[str, Any]) -> None:
    now = current(root)
    if version.final == Version(0) or (now and version.order <= now.order):
        raise ReleaseError(f"{version} is not after the released version {now}" if now else f"{version} cannot be a release")
    if version.stage and version.stage not in rules["stages"]:
        raise ReleaseError(f"'{version.stage}' is not one of this project's stages ({', '.join(rules['stages']) or 'none'})")


def _too_small(root: Path, story: Dict[str, Any], version: Version, rules: Dict[str, Any]) -> str:
    now = current(root)
    if now is None or vr.can_carry(version, now, story["change"], rules["before_one"]):
        return ""
    need = vr.smallest_for(now, story["change"], rules["before_one"])
    return f"{story['id']} is a {story['change']} ({story['why']}), which needs {need} or later, not {version}"


def add(root: Path, wanted: str, ids: Sequence[str] = (), step: str = "", stage: str = "") -> Dict[str, Any]:
    """Plan a version, or ``next`` for the proposed one, and move stories into it."""
    rules = _need_rule(root)
    everything = stories(root)
    missing = [i for i in ids if i not in everything]
    if missing:
        raise ReleaseError(f"no spec found for {', '.join(missing)}")
    if wanted != "next" and (step or stage):
        raise ReleaseError("--step and --stage work with `next`, not with an exact version")
    version = _version(propose(root, ids, step, stage)["version"] if wanted == "next" else wanted)
    _check_new(root, version, rules)
    chosen = [everything[i] for i in dict.fromkeys(ids)]
    problems = [p for p in (_too_small(root, s, version, rules) for s in chosen) if p]
    problems += [f"{s['id']} is finished, so its version cannot change" for s in chosen if s["done"]]
    if problems:
        raise ReleaseError("; ".join(problems))
    for story in chosen:
        _assign(root, story, version)
    register(root, str(version))
    return {"version": str(version), "stories": [s["id"] for s in chosen]}


def remove(root: Path, wanted: str) -> Dict[str, Any]:
    """Take an empty planned version out of the plan."""
    version = _version(wanted)
    rows = table(root)
    row = next((r for r in rows if r["version"] == version), None)
    if row is None or row["released"]:
        raise ReleaseError(f"{version} is not a planned version")
    inside = _in_version(stories(root), version)
    if inside:
        raise ReleaseError(f"{version} still holds {', '.join(s['id'] for s in inside)}; move them first")
    _write_table(root, [r for r in rows if r is not row])
    return {"version": str(version), "stories": []}


def pick(root: Path, label: str, text: str, wanted: str = "") -> Dict[str, Any]:
    """The version for one story, from its spec text, before anything is written.

    Without ``wanted`` it is the lowest planned version large enough for the change, or the proposed next one."""
    rules = rule(root)
    if rules is None:
        if wanted:
            _need_rule(root)
        return {"version": None, "note": "No target version: this project has no versioning rule yet. "
                                         "Ask the person which version comes first, then run `agtoosa release rule --first <version>`."}
    story, now = {"id": label, **change_size(text)}, current(root)
    if wanted and wanted != "next":
        version = _version(wanted)
        _check_new(root, version, rules)
        gap = _too_small(root, story, version, rules)
        if gap:
            raise ReleaseError(gap)
        return {"version": str(version), "note": f"Target version {version}."}
    fits = [v for v in planned(root) if (now is None or v.order > now.order) and not _too_small(root, story, v, rules)]
    version = str(fits[0]) if fits and not wanted else propose(root, change=story["change"])["version"]
    return {"version": version, "note": f"Target version {version}: a {story['change']}, because {story['why']}. "
                                        f"To move it: agtoosa release plan <version> {label}"}


def register(root: Path, wanted: str) -> None:
    """Make sure the plan lists this version, and bring the table up to date."""
    version, rows = _version(wanted), table(root)
    if not any(r["version"] == version for r in rows):
        rows.append({"version": version, "released": False, "date": ""})
    _write_table(root, rows)


def place(root: Path, story_id: str) -> Dict[str, Any]:
    """Give an existing story without a version the one that fits it. A story that has one keeps it."""
    story = stories(root).get(story_id)
    if story is None or story["done"] or story["raw_target"]:
        return {"version": story["raw_target"] if story else None, "note": ""}
    found = pick(root, story_id, _text(story["path"]))
    if found["version"]:
        _assign(root, story, _version(found["version"]))
        register(root, found["version"])
    return found


# ---- checks -------------------------------------------------------------------------------------

def story_problem(root: Path, story_id: str) -> str:
    """Why this open story cannot stay in its version, or an empty string."""
    rules = rule(root)
    story = stories(root).get(story_id) if rules else None
    if not rules or not story or story["done"]:
        return ""
    return _story_gap(root, story, rules)


def _story_gap(root: Path, story: Dict[str, Any], rules: Dict[str, Any]) -> str:
    target, now = story["target"], current(root)
    if target is None:
        return f"{story['id']} has no target version" if not story["raw_target"] else f"{story['id']}: '{story['raw_target']}' is not a version"
    if now and target.order <= now.order:
        return f"{story['id']} targets {target}, but {now} is already released"
    return _too_small(root, story, target, rules)


def problems(root: Path) -> List[Dict[str, str]]:
    """Open stories whose version is missing, released or too small, each with its fix."""
    rules = rule(root)
    out = []
    for story in stories(root).values() if rules else []:
        gap = "" if story["done"] or story["parked"] else _story_gap(root, story, rules or {})
        if gap:
            out.append({"story": story["id"], "item": gap, "fix": f"agtoosa release plan next {story['id']}"})
    return out


def record_problems(root: Path, everything: Dict[str, Dict[str, Any]]) -> List[Dict[str, str]]:
    """Check managed table membership, progress and links without rewriting the plan."""
    text = _text(root / PLAN)
    rows = table(root)
    versions = {str(row["version"]) for row in rows}
    out = []
    if (len(versions) != len(rows) or text.count(START) != 1 or text.count(END) != 1
            or render_table(root, rows, text) != text):
        out.append({"story": "", "item": "release table differs from the assigned stories or release dates",
                    "fix": "review the Releases table and refresh it from the specs"})
    master = plan_sync.parse_master_plan(root / PLAN)
    for sid, story in everything.items():
        target = story["target"]
        if target and str(target) not in versions:
            out.append({"story": sid, "item": f"{sid} targets {target} without a release row",
                        "fix": f"review the assignment and plan {target}"})
        if sid in master and (target or "spec_link" in master[sid]):
            expected = story["path"].relative_to(root / "docs").as_posix()
            if master[sid].get("spec_link") != expected:
                out.append({"story": sid, "item": f"{sid} has a missing or mismatched spec link",
                            "fix": f"link to {expected}"})
    for sid, row in master.items():
        if sid not in everything and re.search(r"(?:^|/)spec-DEV-\d+[a-z]?", row.get("spec_link", "")):
            out.append({"story": sid, "item": f"{sid} links to a missing spec",
                        "fix": "restore the spec or repair its link without dropping the story ID"})
    return out


def roadmap(root: Path) -> Dict[str, Any]:
    """Everything ``agtoosa release`` shows. Read-only."""
    rules, now = rule(root), current(root)
    view: Dict[str, Any] = {"rule": rules, "current": str(now) if now else None, "versions": [], "problems": [], "proposal": None}
    if rules is None:
        return {**view, "suggested": suggest_rule(root)}
    everything = stories(root)
    for version in planned(root):
        view["versions"].append({"version": str(version), "stories": [
            {k: s[k] for k in ("id", "title", "change", "done", "tasks", "tasks_done")} for s in _in_version(everything, version)]})
    issues = problems(root) + early_deliveries(root, everything) + record_problems(root, everything)
    return {**view, "problems": issues, "proposal": propose(root)}


def finished_version(root: Path) -> Optional[str]:
    """The lowest planned version when it holds stories and all of them are finished."""
    try:
        waiting = planned(root)
        inside = _in_version(stories(root), waiting[0]) if waiting else []
    except (OSError, ValueError):
        return None
    return str(waiting[0]) if inside and all(s["done"] for s in inside) else None


# ---- releasing ----------------------------------------------------------------------------------

def changelog_heading(root: Path, story_id: str) -> str:
    """Where a shipped story's changelog line goes: under its version when it has one."""
    story = stories(root).get(story_id)
    return f"## {story['target']} (unreleased)" if rule(root) and story and story["target"] else UNRELEASED


def _split_changelog(text: str, version: Version) -> Dict[str, Any]:
    """The changelog without the parts that become this release, and those parts."""
    pieces = re.split(r"(?m)^(?=## )", text)
    taken, kept, at = [], [], None
    for piece in pieces:
        heading, _, body = piece.partition("\n")
        name = heading[3:].replace("(unreleased)", "").strip() if heading.startswith("## ") else ""
        mine = heading.strip() == UNRELEASED or ("(unreleased)" in heading and vr.looks_like_version(name) and vr.read_version(name) == version)
        if mine:
            at = len(kept) if at is None else at
            if body.strip():
                taken.append(body.strip("\n"))
        else:
            kept.append(piece)
    joint = "\n" if all(t.startswith("- ") for t in taken) else "\n\n"
    return {"kept": kept, "entries": joint.join(taken), "at": at if at is not None else min(1, len(kept))}


def readiness(root: Path, wanted: str) -> List[Dict[str, str]]:
    """What blocks a release of this version (``critical``) and what to look at (``warning``)."""
    version = _version(wanted)
    rules = _need_rule(root)
    out: List[Dict[str, str]] = []

    def note(severity: str, message: str) -> None:
        out.append({"severity": severity, "message": message})

    row = next((r for r in table(root) if r["version"] == version), None)
    if row is None or row["released"]:
        note("critical", f"{version} is " + ("already released" if row else "not a planned version; add it with `agtoosa release plan`"))
        return out
    now = current(root)
    if now and version.order <= now.order:
        note("critical", f"{version} is not after the released version {now}")
    everything = stories(root)
    inside = _in_version(everything, version)
    for issue in record_problems(root, everything):
        note("critical", issue["item"] + "; " + issue["fix"])
    for issue in early_deliveries(root, {s["id"]: s for s in inside}):
        note("warning", issue["item"] + "; " + issue["fix"])
    for story in inside:
        if not story["done"]:
            note("critical", f"{story['id']} is not finished ({story['tasks_done']} of {story['tasks']} tasks done); ship it or move it to a later version")
        gap = _too_small(root, story, version, rules)
        if gap:
            note("critical", gap)
    if not _split_changelog(_text(root / CHANGELOG), version)["entries"]:
        note("critical", f"CHANGELOG.md has no entries for {version}")
    for other in planned(root):
        if other.order < version.order:
            note("warning", f"{other} is lower and still planned")
        elif other != version:
            early = [s["id"] for s in _in_version(everything, other) if s["done"]]
            if early:
                note("warning", f"{', '.join(early)} is finished for {other}, so its code goes out with {version} too")
    for name, declared in manifests(root).items():
        if declared != version:
            note("warning", f"{name} says {declared}; set it to {version} before tagging")
    return out


def close_version(root: Path, wanted: str) -> Dict[str, Any]:
    """Date the changelog section and mark the version released in the plan. Tagging stays a separate step."""
    with shipping(root, ReleaseError) as tx:
        return _stage_close(root, wanted, tx)


def _stage_close(root: Path, wanted: str, tx: ReleaseTransaction) -> Dict[str, Any]:
    version = _version(wanted)
    plan = tx.read(root / PLAN)
    changelog = tx.read(root / CHANGELOG)
    found = readiness(root, wanted)
    critical = [i["message"] for i in found if i["severity"] == "critical"]
    if critical:
        raise ReleaseError(f"{version} is not ready, nothing was changed: " + "; ".join(critical))
    day = datetime.date.today().isoformat()
    log = root / CHANGELOG
    parts = _split_changelog(changelog, version)
    kept = [p if p.endswith("\n") else p + "\n" for p in parts["kept"]]
    kept[parts["at"]:parts["at"]] = [f"{UNRELEASED}\n\n", f"## {version} - {day}\n\n{parts['entries']}\n\n"]
    tx.write(log, "".join(kept).rstrip("\n") + "\n")
    rows = [{**r, "released": True, "date": day} if r["version"] == version else r for r in table(root)]
    tx.write(root / PLAN, render_table(root, rows, plan))
    return {"version": str(version), "date": day, "stories": [s["id"] for s in _in_version(stories(root), version)],
            "warnings": [i["message"] for i in found if i["severity"] == "warning"],
            "tag": f"git tag v{version} && git push origin v{version}"}
