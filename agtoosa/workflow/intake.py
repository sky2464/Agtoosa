"""Project intake: context files, goal contracts and readiness gates (DEV-226).

``init`` only ever creates files that are missing, so re-running it is safe and edits are never
overwritten. Unknown answers are written as ``[TODO: ...]`` placeholders, which the readiness
audit then reports.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.parser.scanner import scan_workspace
from agtoosa.workflow import project_layout

CONTEXT_FILES = ("product.md", "tech-stack.md", "workflow.md")
PLACEHOLDER = re.compile(r"\[TODO[^\]]*\]|\{\{[^}\n]*\}\}|<[A-Z][A-Z0-9 _-]{2,}>|\bTBD\b")
STORY_ID = re.compile(r"^(?:DEV-\d+[a-z]?|EPIC-\d+)$")

LANGUAGES = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".go": "Go", ".rs": "Rust", ".java": "Java", ".rb": "Ruby", ".swift": "Swift", ".kt": "Kotlin",
    ".c": "C", ".cpp": "C++", ".cs": "C#", ".php": "PHP", ".sh": "Shell",
}
ENTRY_NAMES = {"__main__.py", "main.py", "cli.py", "app.py", "index.js", "index.ts", "main.go", "main.rs", "server.js"}
JS_FRAMEWORKS = ("next", "react", "vue", "svelte", "express", "astro", "angular", "nuxt", "fastify", "electron")
PY_FRAMEWORKS = ("django", "flask", "fastapi", "typer", "click", "streamlit", "pytest")


@dataclass
class Facts:
    languages: List[str]
    frameworks: List[str]
    entry_points: List[str]

    @property
    def brownfield(self) -> bool:
        return bool(self.languages)


def detect(workspace_root: Path) -> Facts:
    """Read languages, frameworks and entry points from files and manifests."""
    counts: Dict[str, int] = {}
    entries: List[str] = []
    for f in scan_workspace(workspace_root):
        lang = LANGUAGES.get(f.suffix.lower())
        if not lang:
            continue
        counts[lang] = counts.get(lang, 0) + 1
        if f.name in ENTRY_NAMES:
            entries.append(f.relative_to(workspace_root).as_posix())
    frameworks: List[str] = []
    package = workspace_root / "package.json"
    if package.is_file():
        try:
            data = json.loads(package.read_text(encoding="utf-8"))
            deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
            frameworks += [n for n in JS_FRAMEWORKS if n in deps]
        except (json.JSONDecodeError, AttributeError, TypeError):
            pass
    for manifest in ("pyproject.toml", "requirements.txt"):
        path = workspace_root / manifest
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            frameworks += [n for n in PY_FRAMEWORKS if re.search(rf'(^|["\'\n]){n}\b', text) and n not in frameworks]
    return Facts(sorted(counts, key=lambda k: (-counts[k], k)), frameworks, sorted(entries)[:8])


def _todo(value: Optional[str], what: str) -> str:
    value = (value or "").strip()
    return value if value else f"[TODO: {what}]"


def _create(path: Path, text: str, created: List[str], kept: List[str], root: Path) -> None:
    rel = path.relative_to(root).as_posix()
    if path.exists():
        kept.append(rel)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    created.append(rel)


def context_texts(workspace_root: Path, answers: Dict[str, Any], facts: Optional[Facts] = None) -> Dict[str, str]:
    """The project documents ``init`` writes for these answers: relative path to text."""
    facts = facts or detect(workspace_root)
    name = (answers.get("name") or workspace_root.name).strip()
    epics = [e.strip() for e in answers.get("epics") or [] if e.strip()]
    if facts.brownfield:
        stack = (
            f"- Languages: {', '.join(facts.languages)}\n"
            f"- Frameworks: {', '.join(facts.frameworks) or 'none detected'}\n"
            f"- Entry points: {', '.join(facts.entry_points) or 'none detected'}\n"
        )
    else:
        stack = f"- Languages: {_todo(answers.get('stack'), 'languages and runtime')}\n"
    epic_lines = "\n".join(f"- **EPIC-{i:03d}**: {e}" for i, e in enumerate(epics, 1)) or "- [TODO: first epic]"
    return {
        "docs/context/product.md": (
            f"# Product: {name}\n\n## Goal\n{_todo(answers.get('goal'), 'one-sentence outcome')}\n\n"
            f"## Users\n{_todo(answers.get('users'), 'who this is for')}\n\n"
            f"## Success proof\n{_todo(answers.get('proof'), 'how we will know it worked')}\n"
        ),
        "docs/context/tech-stack.md": f"# Tech stack\n\n{stack}",
        "docs/context/workflow.md": (
            "# Workflow\n\n"
            f"{_todo(answers.get('workflow'), 'how work is specified, tested, reviewed and shipped')}\n"
        ),
        "docs/Master-Plan.md": (
            f"# Master Plan: {name}\n\n## Charter\n{_todo(answers.get('goal'), 'why this project exists')}\n\n"
            f"Context: [product](context/product.md), [tech stack](context/tech-stack.md), "
            f"[workflow](context/workflow.md).\n\n## Epics\n{epic_lines}\n"
        ),
    }


def init(workspace_root: Path, answers: Dict[str, Any]) -> Dict[str, Any]:
    """Create missing context files, Master-Plan charter and the specs directory."""
    facts = detect(workspace_root)
    created: List[str] = []
    kept: List[str] = []
    for rel, text in context_texts(workspace_root, answers, facts).items():
        _create(workspace_root / rel, text, created, kept, workspace_root)
    (workspace_root / "docs" / "specs").mkdir(parents=True, exist_ok=True)
    return {"mode": "brownfield" if facts.brownfield else "greenfield", "created": created, "kept": kept}


def goal_contract(workspace_root: Path, kind: str, outcome: str, proof: str, story_id: Optional[str] = None) -> Dict[str, Any]:
    """Write a Goal Contract for the project or one story. Existing contracts are never overwritten."""
    if kind == "story":
        if not story_id or not STORY_ID.match(story_id):
            raise ValueError("a story goal needs an id like DEV-012")
        path = workspace_root / "docs" / "goals" / f"{story_id}.md"
        subject = story_id
    else:
        path = workspace_root / "docs" / "goals" / "project.md"
        subject = "project"
    created: List[str] = []
    kept: List[str] = []
    _create(path, (
        f"# Goal Contract: {subject}\n\n## Outcome\n{_todo(outcome, 'what will be true when done')}\n\n"
        f"## Success proof\n{_todo(proof, 'the observable check that shows it')}\n"
    ), created, kept, workspace_root)
    return {"created": created, "kept": kept, "path": path.relative_to(workspace_root).as_posix()}


def placeholders(path: Path) -> List[str]:
    return PLACEHOLDER.findall(path.read_text(encoding="utf-8", errors="replace"))


def unfilled_context(workspace_root: Path) -> List[Dict[str, Any]]:
    """List the context files and Master-Plan that still hold placeholders, with a count each."""
    found: List[Dict[str, Any]] = []
    for name in CONTEXT_FILES:
        path = workspace_root / "docs" / "context" / name
        if path.is_file() and (count := len(placeholders(path))):
            found.append({"file": f"docs/context/{name}", "count": count})
    # The Master-Plan is long-lived prose, so only the onboarding marker counts there.
    plan = workspace_root / "docs" / "Master-Plan.md"
    if plan.is_file() and (count := plan.read_text(encoding="utf-8", errors="replace").count("[TODO:")):
        found.append({"file": "docs/Master-Plan.md", "count": count})
    return found


def _graph_state(workspace_root: Path) -> str:
    db = workspace_root / ".agtoosa" / "graph.db"
    if not db.exists():
        return "missing"
    from agtoosa.graph.store import GraphStore
    fingerprints = GraphStore(db).get_fingerprints()
    current = {}
    for f in scan_workspace(workspace_root):
        try:
            current[f.relative_to(workspace_root).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
        except OSError:
            continue
    return "fresh" if current == fingerprints else "stale"


def readiness(workspace_root: Path) -> Dict[str, Any]:
    """Audit the gates a project needs before agents work on it. Each failure carries its fix."""
    from agtoosa.core.agent_rules import AgentWorkflowEnforcer

    gates: List[Dict[str, Any]] = []

    def gate(name: str, ok: bool, detail: str, fix: str) -> None:
        gates.append({"gate": name, "ok": ok, "detail": "" if ok else detail, "fix": "" if ok else fix})

    for name in CONTEXT_FILES:
        path = workspace_root / "docs" / "context" / name
        if not path.is_file():
            gate(f"context:{name}", False, "file is missing", "agtoosa onboard")
            continue
        found = placeholders(path)
        gate(f"context:{name}", not found, f"{len(found)} placeholder(s), first: {found[0] if found else ''}",
             f"edit docs/context/{name} and replace the placeholders")

    plan = workspace_root / "docs" / "Master-Plan.md"
    epic_specs = list((workspace_root / "docs" / "specs").glob("epic-*.md"))
    listed = bool(plan.is_file() and re.search(r"EPIC-\d+", plan.read_text(encoding="utf-8", errors="replace")))
    gate("epic", listed or bool(epic_specs), "no epic recorded", "add an EPIC-001 line under '## Epics' in docs/Master-Plan.md")
    gate("specs-dir", (workspace_root / "docs" / "specs").is_dir(), "docs/specs is missing", "agtoosa onboard")
    unread = project_layout.unread_specs(workspace_root)
    gate("specs-read", not unread, f"no story could be read from {', '.join(unread[:3])}" + (f" and {len(unread) - 3} more" if len(unread) > 3 else ""),
         "start each spec with a heading like '# DEV-012: Title'")
    renames = project_layout.wrong_case(workspace_root)
    gate("docs-case", not renames, project_layout.case_problem(renames), project_layout.case_fix(renames))
    gate("guardrails", AgentWorkflowEnforcer(workspace_root).is_enforced(), "agent rules are not installed", "agtoosa onboard")
    state = _graph_state(workspace_root)
    gate("graph", state == "fresh", f"knowledge graph is {state}", "agtoosa graph build")

    return {"ready": all(g["ok"] for g in gates), "gates": gates}
