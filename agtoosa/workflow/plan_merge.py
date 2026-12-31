"""Merge the Master-Plan and the changelog without conflicts between parallel stories (DEV-353).

Every story that ships adds a changelog entry, a Delivered row, drops its queue row and changes the release
progress line. Two stories built side by side therefore always touch the same lines. A plain line merge stops
there; this merge knows what those lines mean:

* changelog entries and table rows are keyed by story id (or version), so both sides are kept once each;
* a story row that says Shipped or Done wins over the same story's older row;
* release rows keep additions from either side and respect removals from the base; planned progress is
  counted again from the Shipped and Done rows of the merged plan (``agtoosa release`` later recounts from specs);
* a queue row is dropped when the merged plan lists that story as shipped.

``docs/plan/plan.json`` is merged as data, key by key, because a line merge can mix two stories into one (DEV-365).

Anything else, such as two different edits of the same paragraph, is left as a normal conflict.
"""

import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.workflow import planning

DRIVER = "agtoosa-plan"
__benchmark_args__ = {
    "_join_release": (
        "| 1.0.0 | Planned | — | 1 of 2 stories done | DEV-2, DEV-3 |",
        "| 1.0.0 | Planned | — | 1 of 3 stories done | DEV-1, DEV-2, DEV-4 |",
        "| 1.0.0 | Planned | — | 1 of 2 stories done | DEV-1, DEV-2 |",
    ),
}
FILES = ("CHANGELOG.md", "docs/Master-Plan.md", planning.PLAN.as_posix())
# git runs the driver through sh. The driver exits 0 (merged) or 1 (a conflict is left, with markers). Any other
# exit, such as agtoosa missing (127) or an older agtoosa without this command (2), falls back to git's own merge,
# so a missing or old tool never keeps only one side.
DRIVER_COMMAND = ("agtoosa merge-driver run %O %A %B %P; s=$?; "
                  "if [ $s -gt 1 ]; then git merge-file %A %O %B; else exit $s; fi")

HUNK = re.compile(r"^<<<<<<< [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n", re.S | re.M)
QUEUE_ROW = re.compile(r"^\|\s*\d+\s*\|\s*\**(DEV-\d+)\**\s*\|")
STORY_ROW = re.compile(r"^\|\s*\**(DEV-\d+)\**\s*\|")
ENTRY = re.compile(r"^- \**(DEV-\d+)\**:")
RELEASE_ROW = re.compile(r"^\|\s*(\d+\.\d+\.\d+[^\s|]*)\s*\|\s*(Planned|Released)\s*\|")
PROGRESS = re.compile(r"\d+ of \d+ stories done")
DONE = re.compile(r"\|\s*(?:✅\s*)?(Shipped|Done)\b", re.I)
QUEUE_HEADING = re.compile(r"^## Next Development Queue")
SEPARATOR = re.compile(r"^\|[\s:|-]+\|\s*$")
HEADER = re.compile(r"^\|\s*(#|Story|Version|Task)\s*\|")


def _key(line: str) -> Optional[Tuple[str, str]]:
    if SEPARATOR.match(line):
        return "separator", ""
    header = HEADER.match(line)
    if header:
        return "header", header.group(1)
    for kind, pattern in (("queue", QUEUE_ROW), ("story", STORY_ROW), ("entry", ENTRY), ("release", RELEASE_ROW)):
        m = pattern.match(line)
        if m:
            return kind, m.group(1)
    return None


def _story_ids(row: str) -> List[str]:
    cells = [c.strip() for c in row.strip().strip("|").split("|")]
    return re.findall(r"DEV-\d+", cells[-1]) if cells else []


def _join_release(ours: str, theirs: str, base: str = "") -> str:
    old, left, right = (set(_story_ids(row)) for row in (base, ours, theirs))
    members = (left & right) | ((left | right) - old)
    ids = sorted(members, key=lambda s: int(s.split("-")[1]))
    cells = ours.rstrip("\n").rstrip().rstrip("|").split("|")
    cells[-1] = f" {', '.join(ids)} " if ids else " — "
    return "|".join(cells) + "|\n"


def _cells(line: str) -> int:
    return line.count("|")


def _pick(kind: str, first: str, second: str) -> str:
    """Two lines with one key: the shipped row, else the row with more columns, else the branch's own line."""
    if kind in ("story", "queue") and DONE.search(first) != DONE.search(second):
        return first if DONE.search(first) else second
    if _cells(first) != _cells(second):
        return first if _cells(first) > _cells(second) else second
    return second


def resolve_hunk(ours: str, theirs: str, base_rows: Optional[Dict[str, str]] = None) -> Optional[Tuple[str, List[str]]]:
    """Both sides of one conflict, merged by key; ``None`` when a line has no key and the sides differ.

    The other side's lines come first: when a branch takes in main, main's older entries stay above the branch's."""
    if ours == theirs:
        return ours, []
    merged: Dict[Tuple[str, str], str] = {}
    order: List[Tuple[str, str]] = []
    for side in (theirs, ours):
        for line in side.splitlines(True):
            if not line.strip():
                continue
            key = _key(line)
            if key is None:
                return None
            if key in merged and key[0] == "release":
                merged[key] = _join_release(merged[key], line, (base_rows or {}).get(key[1], ""))
            elif key in merged:
                merged[key] = _pick(key[0], merged[key], line)
            else:
                merged[key] = line if line.endswith("\n") else line + "\n"
                order.append(key)
    releases = [k[1] for k in order if k[0] == "release"]
    return "".join(merged[k] for k in order), releases


def _shipped(text: str) -> set:
    out = set()
    for line in text.splitlines():
        m = STORY_ROW.match(line)
        if m and DONE.search(line):
            out.add(m.group(1))
    return out


def _tidy_plan(text: str) -> str:
    """Drop queue rows of shipped stories and count each planned release from the merged Delivered rows."""
    shipped, lines, in_queue = _shipped(text), [], False
    for line in text.splitlines(True):
        if line.startswith("## "):
            in_queue = bool(QUEUE_HEADING.match(line))
        q = QUEUE_ROW.match(line)
        if in_queue and q and q.group(1) in shipped:
            continue
        r = RELEASE_ROW.match(line)
        if r and r.group(2) == "Planned":
            ids = _story_ids(line)
            cells = line.split("|")
            if len(cells) >= 6 and (PROGRESS.fullmatch(cells[4].strip()) or cells[4].strip() == "—"):
                progress = f"{sum(i in shipped for i in ids)} of {len(ids)} stories done" if ids else "—"
                cells[4] = f" {progress} "
                line = "|".join(cells)
        lines.append(line)
    return "".join(lines)


class _Conflict(Exception):
    """Both sides changed one value differently."""


_MISSING = object()


def _unique(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("a key is repeated")
    return out


def _merge_value(base: Any, ours: Any, theirs: Any, key: str = "") -> Any:
    if ours == theirs or theirs == base:
        return ours
    if ours == base:
        return theirs
    if isinstance(ours, dict) and isinstance(theirs, dict):
        old = base if isinstance(base, dict) else {}
        merged = {k: _merge_value(old.get(k, _MISSING), ours.get(k, _MISSING), theirs.get(k, _MISSING), k)
                  for k in {**theirs, **ours}}
        return {k: v for k, v in merged.items() if v is not _MISSING}
    if key == "status" and "done" in (ours, theirs):
        return "done"
    raise _Conflict(key)


def _destinations(text: str) -> Dict[str, str]:
    """A story has one destination across all release rows, even across unrelated Git hunks."""
    return _unique([(story, row.group(1)) for line in text.splitlines()
                    if (row := RELEASE_ROW.match(line)) for story in _story_ids(line)])


def _merge_plan_json(base: str, ours: str, theirs: str) -> Optional[str]:
    """The plan file merged by key; ``None`` when a person has to decide."""
    try:
        old, mine, other = (json.loads(t or "{}", object_pairs_hook=_unique) for t in (base, ours, theirs))
        if not all(isinstance(p, dict) for p in (old, mine, other)):
            return None
        plan = _merge_value(old, mine, other)
    except (ValueError, _Conflict):
        return None
    return planning.dump(plan)


def merge_text(base: str, ours: str, theirs: str, path: str = "") -> Tuple[str, bool]:
    """Three-way merge of one file. Returns the text and whether every conflict was resolved."""
    is_json = path.replace("\\", "/").endswith(planning.PLAN.as_posix())
    if is_json:
        plan = _merge_plan_json(base, ours, theirs)
        if plan is not None:
            return plan, True
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for name, text in (("ours", ours), ("base", base), ("theirs", theirs)):
            f = Path(tmp) / name
            f.write_text(text, encoding="utf-8", newline="")
            files.append(str(f))
        done = subprocess.run(["git", "merge-file", "-p", "-L", "ours", "-L", "base", "-L", "theirs", *files],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode < 0 or done.returncode > 127:
        raise RuntimeError(f"git merge-file failed: {done.stderr.strip()}")
    text, clean = done.stdout, True
    if is_json:  # git may join the lines without markers, but the values still disagree
        return text, False

    base_rows = {r.group(1): line for line in base.splitlines() if (r := RELEASE_ROW.match(line))}

    def fix(m: "re.Match[str]") -> str:
        nonlocal clean
        got = resolve_hunk(m.group(1), m.group(2), base_rows)
        if got is None:
            clean = False
            return m.group(0)
        return got[0]

    text = HUNK.sub(fix, text)
    if base_rows or any(RELEASE_ROW.match(line) for line in text.splitlines()):
        # Git can merge two different moves without a textual conflict. Check the complete
        # result against one three-way value per story, including deletion as a destination.
        try:
            expected = _merge_value(_destinations(base), _destinations(ours), _destinations(theirs))
            if _destinations(text) != expected:
                raise _Conflict("release membership")
        except (ValueError, _Conflict):
            left, right = ours.rstrip("\n"), theirs.rstrip("\n")
            return f"<<<<<<< ours\n{left}\n=======\n{right}\n>>>>>>> theirs\n", False
    if path.replace("\\", "/").endswith("Master-Plan.md"):
        text = _tidy_plan(text)
    return text, clean


def run_driver(base: Path, current: Path, other: Path, path: str = "") -> int:
    """git merge driver: write the result into ``current``; 0 when clean, 1 when a conflict is left."""
    read = lambda p: p.read_text(encoding="utf-8", errors="replace")  # noqa: E731
    text, clean = merge_text(read(base), read(current), read(other), path)
    current.write_text(text, encoding="utf-8", newline="")
    return 0 if clean else 1


def install(root: Path) -> Dict[str, object]:
    """Point CHANGELOG.md, docs/Master-Plan.md and docs/plan/plan.json at the driver, in .gitattributes and this clone's git config."""
    attrs = root / ".gitattributes"
    text = attrs.read_text(encoding="utf-8") if attrs.is_file() else ""
    wanted = [f"{f} merge={DRIVER}" for f in FILES]
    missing = [w for w in wanted if w not in text.splitlines()]
    if missing:
        attrs.write_text(text + ("" if not text or text.endswith("\n") else "\n") + "\n".join(missing) + "\n",
                         encoding="utf-8")
    for key, value in (("name", "Agtoosa plan and changelog merge (DEV-353)"), ("driver", DRIVER_COMMAND)):
        subprocess.run(["git", "-C", str(root), "config", f"merge.{DRIVER}.{key}", value], check=True,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {"gitattributes": [w for w in wanted], "added": missing, "driver": DRIVER_COMMAND}
