"""Spec authoring: new, quick, approve, amend (DEV-227).

Specs are written in the format ``MarkdownDocParser`` already reads, so a new spec is a story
node with criteria and tasks as soon as it is indexed. Approval is refused while the spec has
must-fix gaps, and any amendment after approval is logged and sends the story back for approval.
"""

import datetime
from agtoosa.core import criteria as criterion_reader
import getpass
import hashlib
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from agtoosa.core import safe_write
from agtoosa.core.model import NodeType
from agtoosa.core.story_ids import story_number
from agtoosa.security import approvals
from agtoosa.parser.doc_parser import MarkdownDocParser

STORY_ID = re.compile(r"^DEV-\d+[a-z]?$")
ANY_DEV_ID = re.compile(r"\bDEV-(\d+)[a-z]?\b")
# Exercise real, read-only allocation against the checkout containing this module.
__benchmark_args__ = {"next_id": (Path(__file__).resolve().parents[2],)}
PLACEHOLDER = re.compile(r"\[TODO[^\]]*\]|\{\{[^}\n]*\}\}|\bTBD\b")
STATUS_LINE = re.compile(r"^(>?\s*\*\*Status:\*\*)[^\n]*$", re.MULTILINE)


class SpecError(ValueError):
    pass


def _line(text: str) -> str:
    """Collapse user input to one line so it cannot inject headings or list items."""
    return " ".join(str(text or "").split())


def _specs_dir(root: Path) -> Path:
    return root / "docs" / "specs"


def _allocated_ids(root: Path) -> set[int]:
    """Read story declarations, not incidental examples in titles or narrative."""
    ids = {int(n) for n in ANY_DEV_ID.findall(_branch_names(root))}
    for folder in (_specs_dir(root), root / "docs/archive/specs"):
        for path in folder.glob("*.md"):
            if not path.is_file() or path.is_symlink():
                continue
            filename = re.match(r"^(?:spec-)?DEV-(\d+)[a-z]?\b", path.stem)
            if filename:
                ids.add(int(filename[1]))
            header = MarkdownDocParser.STORY_HEADER_REGEX.search(path.read_text(encoding="utf-8", errors="replace"))
            if header and header[1].startswith("DEV-"):
                ids.add(story_number(header[1]))
    plan = root / "docs/Master-Plan.md"
    if plan.is_file() and not plan.is_symlink():
        for line in plan.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lstrip().startswith("|"):
                for cell in line.split("|"):
                    value = cell.strip(" *`")
                    if re.fullmatch(r"DEV-\d+[a-z]?(?:,\s*DEV-\d+[a-z]?)*", value):
                        ids.update(map(int, ANY_DEV_ID.findall(value)))
                    ids.update(map(int, re.findall(r"\((?:archive/)?specs/spec-DEV-(\d+)[a-z]?\b", cell)))
            else:
                declaration = re.match(r"^\s*(?:queued\s+|#{1,6}\s+)?DEV-(\d+)[a-z]?\s*(?::|$)", line)
                if declaration:
                    ids.add(int(declaration[1]))
    return ids


def next_id(root: Path) -> str:
    """One past all allocated stories, including archived and branch-only work."""
    return f"DEV-{max(_allocated_ids(root), default=0) + 1:03d}"


def _branch_names(root: Path) -> str:
    """Local and remote branch names, so a new story never takes an id an open branch holds (DEV-354)."""
    try:
        done = subprocess.run(["git", "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes"],
                              cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    if done.returncode != 0:
        return ""
    return re.sub(r"(?i)\bdev-", "DEV-", done.stdout)


def find_spec(root: Path, story_id: str) -> Path:
    if not STORY_ID.match(story_id or ""):
        raise SpecError("expected a story id like DEV-012")
    matches = sorted(_specs_dir(root).glob(f"spec-{story_id}-*.md")) + sorted(_specs_dir(root).glob(f"spec-{story_id}.md"))
    if not matches:
        raise SpecError(f"no spec found for {story_id} in docs/specs")
    return matches[0]


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "story"


def _interview_section(pairs: Sequence[Tuple[str, str]], decisions: Optional[Dict[str, str]] = None) -> str:
    """The record that ``spec approve`` checks (DEV-316). Empty parts say so instead of holding a placeholder."""
    asked = [(_line(q), _line(a)) for q, a in pairs if _line(a)]
    lines = "\n".join(f"- **Q{i}**: {q} — **Answer:** {a}" for i, (q, a) in enumerate(asked, 1)) or "- Nothing recorded yet."
    decided = "\n".join(f"- **{name}**: {_line((decisions or {}).get(name, ''))}".rstrip()
                        for name in ("Scope", "Excluded", "Constraints", "Proof", "Risks", "Open"))
    return ("## Interview\n\n### Found without asking\n\n- Nothing recorded yet.\n\n"
            f"### Asked and answered\n\n{lines}\n\n### Decisions\n\n{decided}\n\n### Assumptions\n\n- None recorded.\n\n")


def create(
    root: Path,
    title: str,
    goal: str = "",
    proof: str = "",
    criteria: Optional[List[str]] = None,
    tasks: Optional[List[str]] = None,
    quick: bool = False,
    extra_sections: Optional[List[str]] = None,
    interview: Optional[Sequence[Tuple[str, str]]] = None,
    change: str = "",
    target_version: str = "",
    decisions: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Write a new spec and its plan row. ``extra_sections`` are ready-made markdown sections added at the end.

    The story joins a planned release: ``target_version``, or the one that fits its ``change`` (fix, feature, breaking).
    A full spec records its interview; ``interview`` holds (question, answer) pairs already given."""
    title = _line(title)
    if not title:
        raise SpecError("a title is required")
    criteria = [_line(c) for c in criteria or [] if _line(c)]
    tasks = [_line(t) for t in tasks or [] if _line(t)]
    if quick:
        goal = _line(goal) or title
        proof = _line(proof) or "the change is visible and tests pass"
        criteria = criteria or [f"{title} works and tests pass"]
        tasks = tasks or [title]
    story_id = next_id(root)
    path = _specs_dir(root) / f"spec-{story_id}-{_slug(title)}.md"
    ac = "\n".join(f"- **AC-{i}**: {c}" for i, c in enumerate(criteria, 1)) or "- **AC-1**: [TODO: observable criterion]"
    todo = "\n".join(f"- [ ] **Task 1.{i}**: {t}" for i, t in enumerate(tasks, 1)) or "- [ ] **Task 1.1**: [TODO: first slice]"
    body = (
        f"# {story_id}: {title}\n\n"
        f"> **Cycle:** {story_id}  \n"
        f"> **Status:** Planned  \n"
        f"> **Type:** {'quick' if quick else 'story'}{'' if quick else '  '}\n"
        + ("" if quick else "> **Interview:** decisions\n")
        + "\n---\n\n"
        + ("" if quick else _interview_section(interview or [], decisions))
        +
        f"## 1. Goal Contract\n\n- Outcome: {_line(goal) or '[TODO: what will be true when done]'}\n"
        f"- Success proof: {_line(proof) or '[TODO: how it will be shown]'}\n\n"
        f"## 2. Acceptance Criteria\n\n{ac}\n\n"
        f"## 3. Tasks\n\n{todo}\n\n"
        f"## 4. Dependencies\n\n- None recorded.\n"
        + "".join(f"\n{section}" for section in extra_sections or [] if section)
    )
    from agtoosa.workflow import release_plan
    if change:
        body = release_plan.set_header(body, "Change", change)
    release = release_plan.pick(root, story_id, body, target_version)
    if release["version"]:
        body = release_plan.set_header(body, "Target version", release["version"])
    path.parent.mkdir(parents=True, exist_ok=True)
    # Different titles yield different paths, so serialize creation by ID, not slug.
    reservation = path.parent / f".{story_id}.lock"
    try:
        reservation.mkdir()
    except FileExistsError as exc:
        raise SpecError(f"{story_id} is being created; retry allocation") from exc
    try:
        if story_number(story_id) in _allocated_ids(root):
            raise SpecError(f"{story_id} is already allocated; retry allocation")
        with path.open("x", encoding="utf-8") as fh:  # never overwrite
            fh.write(body)
    finally:
        reservation.rmdir()
    _add_plan_row(root, story_id, title, path.name)
    if release["version"]:
        release_plan.register(root, release["version"])
    return {"story": story_id, "path": path.relative_to(root).as_posix(), "target_version": release["version"],
            "version_note": release["note"]}


QUEUE_HEADING = "## Next Development Queue"


def _add_plan_row(root: Path, story_id: str, title: str, filename: str) -> None:
    plan = root / "docs" / "Master-Plan.md"
    row_title = title.replace("|", "/")
    text = plan.read_text(encoding="utf-8") if plan.is_file() else "# Master Plan\n"
    header = "| # | Story | Title | Issue | Spec | Parallel |\n|---|---|---|---|---|---|"

    def row(rank: int, parallel: bool = True) -> str:
        return f"| {rank} | {story_id} | {row_title} | — | [spec](specs/{filename}) |" + (" n/a |" if parallel else "")

    if QUEUE_HEADING in text:
        start = text.index(QUEUE_HEADING)
        end = text.find("\n## ", start + len(QUEUE_HEADING))
        end = len(text) if end == -1 else end
        section = text[start:end]
        lines = section.splitlines()
        table_idxs = [i for i, line in enumerate(lines) if line.lstrip().startswith("|")]
        if table_idxs:
            last = table_idxs[-1]
            ranks = []
            for i in table_idxs:
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if cells and cells[0].isdigit():
                    ranks.append(int(cells[0]))
            rank = max(ranks) + 1 if ranks else 1
            top = last  # the first line of the table that gets the row says which columns it has
            while top - 1 in table_idxs:
                top -= 1
            lines.insert(last + 1, row(rank, lines[top].rstrip().endswith("| Parallel |")))
            text = text[:start] + "\n".join(lines) + text[end:]
        else:
            text = text[:start] + f"{QUEUE_HEADING}\n\n{header}\n{row(1)}" + text[end:]
    else:
        text = text.rstrip("\n") + f"\n\n{QUEUE_HEADING}\n\n{header}\n{row(1)}\n"
    plan.parent.mkdir(parents=True, exist_ok=True)
    safe_write.write(plan, text, root=root, label="spec new")


def quality_problems(root: Path, story_id: str) -> List[str]:
    """Must-fix gaps that block approval."""
    path = find_spec(root, story_id)
    text = path.read_text(encoding="utf-8")
    nodes, _ = MarkdownDocParser().parse(path, root)
    problems = list(criterion_reader.parse(text)[1])
    if not any(n.node_type == NodeType.STORY for n in nodes):
        problems.append("the header does not parse as a story (`# DEV-n: title`)")
    if not any(n.node_type == NodeType.CRITERION for n in nodes):
        problems.append("no acceptance criteria (`- **AC-1**: ...`)")
    if not any(n.node_type == NodeType.TASK for n in nodes):
        problems.append("no tasks (`- [ ] **Task 1.1**: ...`)")
    found = PLACEHOLDER.findall(text)
    if found:
        problems.append(f"{len(found)} unfilled placeholder(s), first: {found[0]}")
    from agtoosa.workflow import constitution, spec_quality
    for gap in spec_quality.must_fix(root, story_id):
        if gap not in problems and not gap.startswith("checklist: No unfilled"):
            problems.append(gap)
    problems += [f"constitution: {m}" for m in constitution.blocking_for(root, story_id)]
    from agtoosa.workflow import release_plan
    version_gap = release_plan.story_problem(root, story_id)
    if version_gap:
        problems.append(f"release: {version_gap}; run `agtoosa release plan next {story_id}`")
    return problems


def _set_status(text: str, status: str) -> str:
    if STATUS_LINE.search(text):
        return STATUS_LINE.sub(lambda m: f"{m.group(1)} {status}  ", text, count=1)
    return text.replace("\n", f"\n\n> **Status:** {status}\n", 1)


def _append(text: str, heading: str, line: str) -> str:
    if f"\n## {heading}\n" not in text:
        text = text.rstrip("\n") + f"\n\n## {heading}\n\n"
        return text + line + "\n"
    start = text.index(f"\n## {heading}\n") + len(heading) + 5
    end = text.find("\n## ", start)
    end = len(text) if end == -1 else end
    return text[:end].rstrip("\n") + "\n" + line + "\n" + text[end:]


def is_approved(text: str) -> bool:
    status = STATUS_LINE.search(text)
    return bool(status and "build-ready" in status.group(0).lower())


def _mark_plan_build_ready(root: Path, story_id: str) -> bool:
    """Update a legacy status row if one exists; never touch the five-column queue tables."""
    plan = root / "docs" / "Master-Plan.md"
    if not plan.is_file():
        return False
    old = plan.read_text(encoding="utf-8")
    if not re.search(rf"^\| *{re.escape(story_id)} *\|", old, re.MULTILINE):
        return False
    keep_progress = ("in progress", "tasks complete", "shipped", "done", "delivered")

    def swap(match: re.Match) -> str:
        current = match.group(2).strip().lower()
        if current.startswith(keep_progress):
            return match.group(0)
        return f"{match.group(1)} Build-ready {match.group(3)}"

    pattern = re.compile(rf"^(\| *{re.escape(story_id)} *\|[^|\n]*\|)\s*([^|\n]*?)\s*(\|)", re.MULTILINE)
    new, count = pattern.subn(swap, old, count=1)
    if not count or new == old:
        return False
    safe_write.write(plan, new, root=root, label="spec approve")
    return True


def default_approver(root: Path) -> str:
    """Resolve the approving person without prompting: git user.name, then OS user."""
    try:
        result = subprocess.run(
            ["git", "config", "--get", "user.name"],
            cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=2,
        )
        name = _line(result.stdout)
        if result.returncode == 0 and name:
            return name
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        return _line(getpass.getuser()) or "human"
    except Exception:
        return "human"


def approve(root: Path, story_id: str, approver: str = "", made_by: Optional[str] = None) -> Dict[str, Any]:
    approver = _line(approver) or default_approver(root)
    if not approver:
        raise SpecError("an approver name is required")
    path = find_spec(root, story_id)
    text = path.read_text(encoding="utf-8")
    if is_approved(text):
        raise SpecError(f"{story_id} is already approved; use 'spec amend' to change it")
    from agtoosa.workflow import release_plan
    if release_plan.place(root, story_id)["version"]:  # a spec from before the versioning rule gets its version here
        text = path.read_text(encoding="utf-8")
    problems = quality_problems(root, story_id)
    if problems:
        raise SpecError("approval refused, fix first: " + "; ".join(problems))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    day = datetime.date.today().isoformat()
    text = _set_status(text, "Build-ready")
    how = made_by or (approvals.AGENT if approvals.caller_identity() == approvals.AGENT else "")
    by_agent = ", recorded by an agent" if how == approvals.AGENT else ""
    text = _append(text, "Approval", f"- {day}: approved by {approver} (spec {digest}){by_agent}")
    safe_write.write(path, text, root=root, label="spec approve")
    record = approvals.create(root, story_id, "spec", path, approver, made_by=made_by)
    plan_updated = _mark_plan_build_ready(root, story_id)
    return {"story": story_id, "path": path.relative_to(root).as_posix(), "approved_by": approver,
            "made_by": record.get("made_by"), "digest": digest, "plan_updated": plan_updated}


def amend(root: Path, story_id: str, note: str) -> Dict[str, Any]:
    note = _line(note)
    if not note:
        raise SpecError("an amendment note is required")
    path = find_spec(root, story_id)
    text = path.read_text(encoding="utf-8")
    reapprove = is_approved(text)
    day = datetime.date.today().isoformat()
    suffix = " (after approval; needs re-approval)" if reapprove else ""
    text = _append(text, "Amendments", f"- {day}: {note}{suffix}")
    if reapprove:
        text = _set_status(text, "Amended, needs re-approval")
    safe_write.write(path, text, root=root, label="spec amend")
    return {"story": story_id, "path": path.relative_to(root).as_posix(), "needs_reapproval": reapprove}
