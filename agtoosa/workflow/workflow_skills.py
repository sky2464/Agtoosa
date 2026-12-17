"""Workflows as on-demand skills (DEV-201).

Each workflow is one skill directory. Only the short ``description`` is loaded into the agent
context up front; the body is read when the agent invokes the skill. ``upfront_cost`` reports
the always-loaded size so it can be budgeted and tested.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.core import safe_write

SKILL_PREFIX = "agtoosa-"
MAX_DESCRIPTION_CHARS = 200
UPFRONT_BUDGET_CHARS = 1200
MANAGED_MARKER = "<!-- agtoosa-managed-skill -->"


@dataclass(frozen=True)
class WorkflowSkill:
    name: str
    description: str
    body: str

    def render(self) -> str:
        return (
            f"---\nname: {self.name}\ndescription: {self.description}\n---\n\n"
            f"{MANAGED_MARKER}\n{self.body.strip()}\n"
        )


WORKFLOWS: Tuple[WorkflowSkill, ...] = (
    WorkflowSkill(
        "agtoosa-explore",
        "Find where code lives and what depends on it: search, explain a symbol, trace a path, size the blast radius.",
        """# Explore the codebase

1. `agtoosa graph build` if the graph is missing or stale (`agtoosa graph status` shows freshness).
2. Find: `agtoosa query "<question>" --budget 1500` for a token-budgeted context pack.
3. Understand one symbol: `agtoosa graph explain <symbol>` for definition, callers, callees.
4. Connect two things: `agtoosa graph path <from> <to>`.
5. Before changing something: `agtoosa graph impact <symbol>` for upstream blast radius.

If a name is ambiguous the command lists candidates. Rerun with the exact node id.
""",
    ),
    WorkflowSkill(
        "agtoosa-review",
        "Check a change against architecture rules before committing: cycles, layer boundaries, CI gate, PR review.",
        """# Review a change

1. `agtoosa graph build` so the graph matches the working tree.
2. `agtoosa review` for cycles and layer-boundary violations. Do not commit if it fails.
3. `agtoosa guard` for the pre-push drift check.
4. `agtoosa ci check` to run the same gate CI runs.
5. `agtoosa ci pr-bot` for a blast-radius review of a pull request.

Report each failure with the rule it broke and the files involved. Fix the cause, not the check.
""",
    ),
    WorkflowSkill(
        "agtoosa-spec",
        "Read a story's acceptance criteria and tasks, then verify it can ship.",
        """# Work from a spec

1. Read the story: `agtoosa spec <DEV-id>` shows criteria, tasks and status.
2. Build against the criteria. Tick each `- [x] **Task n.m**` in `docs/specs/spec-<id>-*.md` as it lands.
3. Gate: `agtoosa ship <DEV-id>`. Add `--require-evidence` to also demand a linked test.
4. `agtoosa ship all` checks every story.

A story with no tasks and no recorded done status cannot ship. Do not edit a spec to pass the gate.
""",
    ),
    WorkflowSkill(
        "agtoosa-refactor",
        "Plan and apply safe refactors: break dependency cycles, find dead code, roll back a bad change.",
        """# Refactor safely

1. `agtoosa graph build` and `agtoosa review` first, to know the starting state.
2. Cycles: `agtoosa refactor decouple` proposes dependency-injection blueprints.
3. Dead code: `agtoosa refactor dead-code` is a dry run. Read it before applying anything.
4. Verify after each step: rebuild the graph, rerun `agtoosa review` and the tests.
5. Undo: `agtoosa refactor backups` then `agtoosa refactor rollback`.

Apply one change at a time so a rollback is small.
""",
    ),
    WorkflowSkill(
        "agtoosa-architecture",
        "Produce and check architecture documentation: C4 diagrams, wiki, audit, attestation.",
        """# Architecture docs and audit

1. `agtoosa wiki build` generates the living C4 wiki. `agtoosa wiki metrics` shows coupling.
2. `agtoosa c4` exports C4 diagrams.
3. `agtoosa audit` reviews god nodes and dependency cycles.
4. `agtoosa graph drift` compares documented architecture to the code.
5. `agtoosa attest generate` / `verify` records and checks a signed architecture attestation.
""",
    ),
)


def catalog() -> List[Dict[str, Any]]:
    return [{"name": w.name, "description": w.description, "body_chars": len(w.body)} for w in WORKFLOWS]


def upfront_cost(skills: Tuple[WorkflowSkill, ...] = WORKFLOWS) -> int:
    """Characters an agent loads before invoking any skill: name plus description only."""
    return sum(len(w.name) + len(w.description) for w in skills)


def validate(skills: Tuple[WorkflowSkill, ...] = WORKFLOWS) -> List[str]:
    problems: List[str] = []
    names = set()
    for w in skills:
        if not w.name.startswith(SKILL_PREFIX):
            problems.append(f"{w.name}: name must start with '{SKILL_PREFIX}'")
        if w.name in names:
            problems.append(f"{w.name}: duplicate name")
        names.add(w.name)
        if not w.description or len(w.description) > MAX_DESCRIPTION_CHARS:
            problems.append(f"{w.name}: description must be 1..{MAX_DESCRIPTION_CHARS} chars")
    if upfront_cost(skills) > UPFRONT_BUDGET_CHARS:
        problems.append(f"up-front cost {upfront_cost(skills)} exceeds budget {UPFRONT_BUDGET_CHARS}")
    return problems


_HOST_DIRS = {"claude": (".claude", "skills"), "antigravity": (".agents", "skills"), "gemini": (".agents", "skills")}


def install_workflows(workspace_root: Path, target: str = "all") -> Dict[str, Any]:
    """Write one SKILL.md per workflow. Never overwrite a skill file the user wrote themselves."""
    hosts = ["claude", "antigravity"] if target == "all" else [target]
    installed: List[str] = []
    skipped: List[str] = []
    for host in hosts:
        if host not in _HOST_DIRS:
            continue
        base = workspace_root.joinpath(*_HOST_DIRS[host])
        for w in WORKFLOWS:
            path = base / w.name / "SKILL.md"
            if path.exists() and MANAGED_MARKER not in path.read_text(encoding="utf-8", errors="ignore"):
                skipped.append(str(path))
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            safe_write.write(path, w.render(), root=workspace_root, label="skill install")
            installed.append(str(path))
    return {
        "target": target,
        "installed_files": installed,
        "skipped_user_files": skipped,
        "upfront_chars": upfront_cost(),
    }
