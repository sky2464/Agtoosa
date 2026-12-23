# DEV-277: One-command onboarding for a new or existing repository

> **Cycle:** DEV-277
> **Status:** ✅ Shipped 2026-12-21
> **Type:** story

---

## Problem Statement

Installing the Agtoosa CLI left a new repository owner to run `agtoosa init`, `agtoosa setup`, `agtoosa graph build` and hand-write an MCP configuration in sequence. The README did not surface the one-line installer or a single post-install command, so setting up a fresh repo took several discovery steps.

---

## 1. Goal Contract

- Outcome: after installing the CLI, one `agtoosa onboard` command sets up a new or existing repository non-destructively, and the README and installers point to it.
- Success proof: `tests/test_onboard.py` passes and `agtoosa graph build` followed by `agtoosa review --strict` is green.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa onboard` creates missing context files (`docs/context/*.md`, `docs/Master-Plan.md`, `docs/specs/`), installs agent guardrails, workflow skills and git hooks, adds the agtoosa server to `.mcp.json`, and builds `.agtoosa/graph.db` last so the graph is current.
- **AC-2**: Re-running `agtoosa onboard` is safe: existing context files, user-edited rule files and other `.mcp.json` servers are preserved, and invalid or non-object `.mcp.json` files are left untouched.
- **AC-3**: `--no-git-hooks`, `--no-mcp`, `--no-graph`, `--clean`, `-t/--target` and `--json` control the steps; `-t opencode` writes `.opencode/commands/` slash commands.
- **AC-4**: `README.md`, `install.sh` and `install.ps1` document the one-line install and `agtoosa onboard` for a new repo; `docs/setup-tools.md` documents the command.

## 3. Tasks

- [x] **Task 1.1**: Add `agtoosa/workflow/onboard.py` and `agtoosa/cli/onboard_cmd.py` with the `onboard` subcommand.
- [x] **Task 1.2**: Add `tests/test_onboard.py` covering fresh setup, idempotency, user edits, option flags and invalid `.mcp.json`.
- [x] **Task 1.3**: Update README, setup-tools docs, installer scripts, architecture map and changelog.

## 4. Evidence

- 2026-12-21 Task 1.1-1.2: `python -m pytest tests/test_onboard.py -q` passed (exit 0)
- 2026-12-21 Task 1.3: `python -m agtoosa graph build --clean` then `python -m agtoosa review --strict` approved with zero drift.
