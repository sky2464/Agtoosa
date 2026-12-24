# DEV-290: Six commands and a small chat surface

> **Cycle:** DEV-290  
> **Status:** Build-ready  
> **Type:** story  
> **Epic:** [EPIC-005](epic-005-one-connected-product.md)

---

## Problem Statement

`agtoosa --help` lists 95 top-level names and the MCP server lists 32 tools, so the first screen shows the machinery instead of the path. Each MCP description also takes space in every agent session.

---

## 1. Goal Contract

- Outcome: A new user sees six commands, one next step and plain words, while every advanced feature still works.
- Success proof: `tests/test_simple_surface.py` passes for help, the no-argument line, MCP and wording, and a compatibility test parses all 95 recorded command names.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa --help` lists exactly `onboard`, `spec`, `next`, `query`, `status` and `ship`, plus one line that names `agtoosa help all`.
- **AC-2**: `agtoosa help all` lists every command grouped as Graph, Specs, Plan, Agents and Admin, and a test shows all 95 recorded top-level names still parse.
- **AC-3**: `agtoosa` with no arguments prints the project state in one line and at most two next steps, and exits 0.
- **AC-4**: MCP `tools/list` returns at most 8 tools by default; `agtoosa mcp --all-tools` returns all, and a hidden tool called by name still runs.
- **AC-5**: The `/ag` skill takes a plain request to a drafted spec, asks the person to approve, then offers `next auto`; a test shows its instructions use only the six commands.
- **AC-6**: Default output of the six commands contains none of the terms PageRank, submodular, Fiedler, Laplacian, curvature or Monte Carlo; `--explain` shows the method and its numbers.
- **AC-7**: When a finding needs an advanced command, the output of `next` and `status` contains that one command; with no such finding it contains none.
- **AC-8**: On an empty fixture repository, `agtoosa onboard` followed by `agtoosa next` prints a runnable first step.

## 3. Tasks

- [x] **Task 1.1**: Record the current command and MCP tool names as a compatibility fixture (AC-2, AC-4).
- [x] **Task 1.2**: Group the help output and add `help all` (AC-1, AC-2).
- [x] **Task 1.3**: Add the no-argument state line from the shared snapshot (AC-3).
- [x] **Task 1.4**: Add the default MCP tool set and `--all-tools` (AC-4).
- [x] **Task 1.5**: Map findings to one advanced command each and show it only when needed (AC-7).
- [x] **Task 1.6**: Move method terms behind `--explain` and add the wording test (AC-6).
- [x] **Task 1.7**: Rewrite the `/ag` skills around the six commands (AC-5).
- [x] **Task 1.8**: Rewrite the README quick start and the simple-flow page, and test the first run (AC-8).

### Files

- `agtoosa/cli/main.py`, `agtoosa/cli/help_cmd.py` (new), `agtoosa/mcp/server.py`, `agtoosa/workflow/start.py`, `agtoosa/workflow/workflow_skills.py`
- `tests/test_simple_surface.py` (new), `tests/fixtures/surface/commands.json` (new), `README.md`, `docs/simple-flow.md`

### Design notes

- Commands and tools are hidden from the default lists, never removed or renamed.
- Default MCP tools: ask the project, search, symbol, impact, compile context, investigate, next work order and verify ship. Confirm against recorded tool use before fixing the list.
- Logging: no new records; the existing local command log is unchanged.

### Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Hidden MCP tools | Elevation of privilege: hiding a tool is mistaken for blocking it | Hiding is presentation only; read-only mode and policy checks still decide what may run |
| Project text to state line | Tampering: a story title contains control characters | Titles are stripped to printable single-line text |
| State line | Information disclosure: not applicable, shows only tracked plan fields | Existing redaction applies |
| Start-up | Denial of service: a slow snapshot delays every bare command | The bare command uses the time limits of DEV-287 |
| Caller identity | Spoofing: not applicable, local process with the user's rights | None needed |
| Command use | Repudiation: not applicable, no new state-changing action | None needed |

## 4. Dependencies

- DEV-289 for the shared snapshot and `next auto`. The help and MCP tasks can start earlier.

## Approval

- 2026-12-23: approved by Navid (spec fca7c2153954)

## Evidence

- 2026-12-23 Task 1.1: `python -m pytest tests/test_simple_surface.py -q` passed (exit 0)
- 2026-12-23 Task 1.2: `python -m pytest tests/test_simple_surface.py -q` passed (exit 0)
- 2026-12-23 Task 1.3: `python -m pytest tests/test_simple_surface.py -q` passed (exit 0)
- 2026-12-23 Task 1.4: `python -m pytest tests/test_simple_surface.py -q` passed (exit 0)
- 2026-12-23 Task 1.5: `python -m pytest tests/test_simple_surface.py -q` passed (exit 0)
- 2026-12-23 Task 1.6: `python -m pytest tests/test_simple_surface.py -q` passed (exit 0)
- 2026-12-23 Task 1.7: `python -m pytest tests/test_simple_surface.py -q` passed (exit 0)
- 2026-12-23 Task 1.8: `python -m pytest tests/test_simple_surface.py -q` passed (exit 0)
