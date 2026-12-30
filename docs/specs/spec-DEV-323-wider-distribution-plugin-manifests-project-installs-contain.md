# DEV-323: Wider distribution: plugin manifests, project installs, container and pre-commit

> **Cycle:** DEV-323  
> **Status:** Build-ready  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Track is product; IDs DEV-320..DEV-324 are the next free numbers (DEV-319 already exists).
- Zero-dependency core (`project.dependencies = []`) and the tier rules in `agtoosa/review/intelligence.py` bind every task: new heavy code sits behind an optional extra and Tier 2 never imports Tier 1.
- Provenance already exists as `EXTRACTED`/`INFERRED` in `agtoosa/core/model.py` and `agtoosa/semantic/guard.py`; specs reuse it rather than adding a new scheme.
- `agtoosa/workflow/global_install.py`, `agtoosa/workflow/adapters.py` and `agtoosa/workflow/workflow_skills.py` support Claude Code, Codex, Copilot, Cursor, Gemini CLI, Kiro, OpenCode, Windsurf and Antigravity.
- There are no plugin manifests (`.claude-plugin/`, `.codex-plugin/`, `gemini-extension.json`), no `Dockerfile` and no `.pre-commit-hooks.yaml`.

### Asked and answered

- **Q1**: How should the five gap categories map to specs? — **Answer:** 5 specs, drop hosted connectors (Sentry/Jira-style ticket ingest is out of scope as non-local).
- **Q2**: Which math should be pinned for communities and path confidence? — **Answer:** Leiden refinement on the existing modularity Q; path confidence = minimum edge confidence (weakest hop), stdlib only.

### Assumptions

- Add adapters for Cline, Roo Code, Aider, Continue, Zed, Amp, Trae and CodeBuddy (8 new assistants, 17 in total).
- `--project` writes into the repo and prints a `git add` hint; the default stays per user.
- The container image is built on python:3.12-slim and runs as a non-root user with the workspace mounted read-only, except for `.agtoosa/`.
- Out of scope: hosted ticket/incident connectors and any cloud service.

## 1. Goal Contract

- Outcome: Let any supported assistant install Agtoosa in one command, per user or per project, plus a container image and a pre-commit hook.
- Success proof: `python -m pytest tests/test_install_platforms.py tests/test_distribution.py -q` passes and `docker build .` succeeds in CI.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa install --platform <name>` works for the 8 new assistants and is idempotent; `agtoosa uninstall` removes only managed files.
- **AC-2**: `agtoosa install --project` writes project-scoped skills and prints the `git add` hint.
- **AC-3**: Plugin manifests are generated from one source of truth, and their version matches `pyproject.toml` (asserted by the version-alignment test).
- **AC-4**: `.pre-commit-hooks.yaml` exposes `agtoosa-review` (runs `agtoosa graph build` then `agtoosa review --strict`).
- **AC-5**: The `Dockerfile` builds a non-root image whose `agtoosa --version` matches the package; no secrets are copied (`.dockerignore` excludes `.env` and `.agtoosa/`).

## 3. Tasks

- [x] **Task 4.1**: Do: add the 8 adapters and the `--project` scope. Change only: `agtoosa/workflow/adapters.py`, `agtoosa/workflow/global_install.py`, `agtoosa/cli/setup_cmds.py`, `tests/test_install_platforms.py`. Leave alone: existing adapter paths. Test: install twice, uninstall. Done when: `python -m pytest tests/test_install_platforms.py -q` passes. (AC-1, AC-2)
- [x] **Task 4.2**: Do: generate plugin manifests and add the pre-commit hook. Change only: `scripts/build_manifests.py`, `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `gemini-extension.json`, `.pre-commit-hooks.yaml`, `tests/test_distribution.py`. Leave alone: `extension/package.json` fields other than version. Test: version alignment. Done when: `python -m pytest tests/test_distribution.py -q` passes. (AC-3, AC-4)
- [x] **Task 4.3**: Do: add the container image. Change only: `Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`. Leave alone: test jobs. Test: CI docker build and `--version` smoke. Done when: the CI docker job is green. (AC-5)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/watcher/hooks.py`: `install_git_hooks`
  - Called by: `cmd_graph_hooks` in `agtoosa/cli/graph_cmd.py`, `cmd_guard` in `agtoosa/cli/guard_cmd.py`, `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py` and 2 more
  - Tests: `test_existing_hook_is_not_overwritten` in `tests/test_hook_preservation.py`, `test_our_own_hook_is_refreshed` in `tests/test_hook_preservation.py`, `test_unreadable_non_text_hook_is_kept` in `tests/test_hook_preservation.py` and 1 more
- `agtoosa/workflow/hook_guard.py`: `install_claude_hooks`, `_memory_project`, `_project_slug`
  - Called by: `cmd_hook` in `agtoosa/cli/hook_cmd.py`, `cmd_review_promote` in `agtoosa/cli/lifecycle_cmd.py`, `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py` and 2 more
  - Tests: `test_install_merges_and_is_idempotent` in `tests/test_hook_guard.py`, `test_uninstall_leaves_other_hooks` in `tests/test_hook_guard.py`, `test_unparseable_settings_are_never_overwritten` in `tests/test_hook_guard.py` and 1 more
- `agtoosa/cli/hook_cmd.py`: `_pre_tool_use`, `cmd_hook`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `run_hook` in `tests/test_hook_guard.py`, `test_hook_pre_tool_use` in `tests/test_verified_cli_c.py`
- `agtoosa/cli/graph_cmd.py`: `cmd_graph_hooks`, `cmd_skill_install`, `cmd_project_query`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_cmd_graph_hooks_9` in `tests/test_verified_cli_b.py`, `test_cmd_skill_install_22` in `tests/test_verified_cli_b.py`
- `agtoosa/workflow/workflow_skills.py`: `install_workflows`, `render_command`
  - Called by: `cmd_tracker` in `agtoosa/cli/delivery_cmds.py`, `cmd_skill_install` in `agtoosa/cli/graph_cmd.py`, `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py` and 1 more
  - Tests: `test_ag_next_installs_and_routes_its_aliases` in `tests/test_ag_next_skill.py`, `test_ag_status_installs_and_routes` in `tests/test_ag_status_skill.py`, `test_internal_skills_are_installed_only_in_the_agtoosa_repo` in `tests/test_existing_project.py` and 13 more

## Approval

- 2026-12-25: approved by Navid (spec 804415b69a35), recorded by an agent
