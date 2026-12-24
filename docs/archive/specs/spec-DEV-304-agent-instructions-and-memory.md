# DEV-304: Agent instructions and memory that stay correct

> **Cycle:** DEV-304  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

A study of the [Claude Code memory documentation](https://code.claude.com/docs/en/memory), checked against this repository on 2026-12-24, found these gaps.

- `agtoosa agent-init` creates `CLAUDE.md` beside an existing `AGENTS.md` without importing it. Claude Code reads only `CLAUDE.md` when both exist, by default, so the user's own `AGENTS.md` rules stop loading. Reproduced on main.
- DEV-252 planned a size and contradiction lint for project instruction files. No command runs it (`MAX_PROJECT_FILE_BYTES` is unused).
- When no remembered rule matches a story, a context pack includes the first three rules anyway.
- Remembered rules live only in `.agtoosa/graph.db`, so deleting the database loses them.
- A remembered rule is advice. Nothing turns a repeated lesson into a check.
- Agent memory entries carry no date unless the writer types one, so stale-entry curation rarely finds them.

---

## 1. Goal Contract

- Outcome: A user's instruction files keep loading after setup, problems in them are reported, rules reach only the work they apply to, and a repeated lesson can become an enforced check
- Success proof: Tests on temp workspaces cover every acceptance criterion, and `agtoosa doctor` runs the instruction audit on this repository
- Non-goals: calling a model; editing a user's own instruction text; enforcing rules on hosts without a pre-tool hook; syncing memory between machines

## 2. Acceptance Criteria

- **AC-1**: When setup creates `CLAUDE.md` and `AGENTS.md` exists, the new file imports `@AGENTS.md` and does not repeat the Agtoosa rules block
- **AC-2**: A `CLAUDE.md` that imports an `AGENTS.md` holding the rules block counts as installed, and a second setup run changes nothing
- **AC-3**: `agtoosa doctor` warns when an `AGENTS.md` is not reached from an existing `CLAUDE.md`
- **AC-4**: `agtoosa doctor` warns about instruction files over 200 lines, duplicate or contradicting entries, missing `@` imports, and backticked file paths that do not exist
- **AC-5**: The instruction audit changes no file
- **AC-6**: `agtoosa review remember` accepts path globs, and a context pack includes a scoped rule only when a file in the pack matches
- **AC-7**: A context pack with no matching rule includes no rule section
- **AC-8**: Remembered rules are kept in a committed text file and survive deleting the graph database, and rules already in the database are copied into it
- **AC-9**: A scoped rule is also written to `.claude/rules/` with its `paths`, in a file Agtoosa manages
- **AC-10**: Remembering the same lesson a second time suggests the command that turns it into a check
- **AC-11**: `agtoosa review promote` adds a denied path or command to the policy contract, only for a person at an interactive terminal, and keeps every existing rule
- **AC-12**: The promote output says which hosts enforce the new check and which only instruct
- **AC-13**: Appending to the agent memory layer dates each new entry that has no date, and curation stays proposal-only

## 3. Tasks

- [x] **Task 1.1**: Import `AGENTS.md` from a new `CLAUDE.md` in `agtoosa/core/agent_rules.py` and `agtoosa/workflow/adapters.py` (AC-1, AC-2)
- [x] **Task 1.2**: Add the instruction audit in `agtoosa/workflow/instruction_audit.py` and report it from `agtoosa/workflow/doctor.py` (AC-3, AC-4, AC-5)
- [x] **Task 1.3**: Store rules in `docs/architecture-rules.md` and scope them by path in `agtoosa/review/memory.py`, `agtoosa/core/context_compiler.py`, `agtoosa/cli/lifecycle_cmd.py` and `agtoosa/cli/main.py` (AC-6, AC-7, AC-8, AC-9)
- [x] **Task 1.4**: Suggest and apply promotion in `agtoosa/review/memory.py`, `agtoosa/security/policy.py`, `agtoosa/cli/lifecycle_cmd.py` and `agtoosa/cli/main.py` (AC-10, AC-11, AC-12)
- [x] **Task 1.5**: Date appended entries in `agtoosa/workflow/agent_memory.py` (AC-13)
- [x] **Task 1.6**: Update `docs/doctor.md`, `docs/operations.md`, `docs/power-users.md` and `docs/architecture-map.md` (AC-4, AC-6, AC-11)

## 4. Dependencies

- DEV-237, DEV-252, DEV-253.

## Evidence

- 2026-12-24: `python -m pytest -n auto --dist loadfile` passed (1710 passed, 44 skipped); `tests/test_instructions_memory.py` covers AC-1 to AC-13
- Also changed: `agtoosa/workflow/devtools.py` (parity accepts an imported rules block), `tests/test_instructions_memory.py`

## Approval

- 2026-12-24: approved by Navid in chat ("approved")
- 2026-12-23: approved by Navid (spec c1a8a276573e)
