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
SHORT_PREFIX = "ag-"
MAX_DESCRIPTION_CHARS = 200
UPFRONT_BUDGET_CHARS = 1500
ENTRY_SKILL = "ag"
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
        "ag",
        "Start here (/ag): look at the project state and say which step is next (plan, build or ship).",
        """# Agtoosa: what is next?

0. `agtoosa track` shows whether this work is `engine` (internal logic) or `product` (next specs) and the rules for it. Say "engine" or "internal logic" in a request to use the engine track for it.
1. `agtoosa next dry` shows the next step and why, without running anything.
2. No project yet (no `docs/` or `.agtoosa/`): run the plan skill, which sets the project up first.
3. No approved spec for the work: use `ag-plan`.
4. An approved spec with open tasks: use `ag-build`.
5. All tasks done: use `ag-ship`.
6. Not sure where things are: `agtoosa hello` for a calm summary, or `agtoosa-explore` to look at the code.

Say the one next step in a sentence, then do it. Do not start a second step in the same turn.
""",
    ),
    WorkflowSkill(
        "ag-plan",
        "Turn a request into an approved spec with acceptance criteria and tasks. Sets the project up on first use.",
        """# Plan the work

0. `agtoosa track` first: follow the plan rules it prints for the current track.
1. First use only: `agtoosa init --no-input --name <name> --goal "<one sentence>"` (skip if `.agtoosa/` exists).
2. Small bug or chore with no spec needed: `agtoosa task "<what>"`, then stop.
3. Otherwise: `agtoosa spec new "<title>"`. Ask at most two questions, only if the goal or the proof is unclear.
4. Fill in acceptance criteria that can be checked, and tasks small enough for one sitting.
5. `agtoosa spec verify <DEV-id>` must pass. Then stop and ask the person to approve.
6. Approval is theirs: `agtoosa spec approve <DEV-id>` is run by a person, never by you.

Do not start building before the spec is approved.
""",
    ),
    WorkflowSkill(
        "ag-build",
        "Build the next task of an approved spec, check it, and tick it off. Includes the architecture review.",
        """# Build the next task

0. `agtoosa track` first: follow the build rules it prints for the current track.
1. `agtoosa next dry` or `agtoosa spec <DEV-id>` to find the open task. Build one task only.
2. `agtoosa graph build`, then make the change.
3. `agtoosa build <DEV-id> --done --test "<test command>"` runs the test and, if green, ticks the task and commits with a `Task:` trailer.
4. `agtoosa review --strict` must pass before moving on. Fix the cause, not the check.
5. Stop at a human checkpoint if the spec has one: `agtoosa checkpoint status <DEV-id>`.
6. Repeat from step 1 until no tasks are open, then suggest `ag-ship`.

If a test fails twice, stop and say what you tried. Do not edit the spec to pass.
""",
    ),
    WorkflowSkill(
        "ag-ship",
        "Check a finished story is ready, then release it: changelog, archive, plan update, short retro.",
        """# Ship a story

1. `agtoosa ship <DEV-id> --readiness` lists blockers (open tasks, missing approval, unproven criteria). Report them and stop if any.
2. With no blockers and the person's go-ahead: `agtoosa ship <DEV-id> --release`.
3. `agtoosa ship retro <DEV-id>` writes a short retro and proposes follow-ups. They are proposals until a person approves them.
4. Deploying (`--deploy`) is only for a person at a terminal. Never run it yourself.

Say what shipped and what the follow-ups are in a few lines.
""",
    ),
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
        if w.name != ENTRY_SKILL and not w.name.startswith((SKILL_PREFIX, SHORT_PREFIX)):
            problems.append(f"{w.name}: name must start with '{SKILL_PREFIX}' or '{SHORT_PREFIX}'")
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
