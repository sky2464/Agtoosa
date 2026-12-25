# DEV-314: The GitHub Action works in any repository

> **Cycle:** DEV-314  
> **Status:** Build-ready  
> **Type:** story

---

## 1. Goal Contract

- Outcome: A repository that is not Agtoosa can use the GitHub Action and get a real verdict on its own code.
- Success proof: A CI job runs the action on a small Node project that has no Python package file and gets the verdict APPROVED, and the same job with an import cycle gets BLOCKED.

## 2. Acceptance Criteria

- **AC-1**: The action installs Agtoosa from the action's own checkout (`github.action_path`) and never installs the caller's project, so a workspace with no `pyproject.toml` or `setup.py` works.
- **AC-2**: The gate reads the repository named by the `workspace` input, `uses: ./` in this repository keeps working, and Python files in the caller's repository are never imported or run.
- **AC-3**: On a clean fixture the step passes and the `verdict` output is APPROVED. On a fixture with an import cycle the step fails and the `verdict` output is BLOCKED.
- **AC-4**: Every input reaches the shell through an environment variable, so a base ref containing shell characters is treated as text and runs nothing. The token is not passed as a command-line argument.
- **AC-5**: `docs/power-users.md` shows a workflow that can be copied as it is, with full git history, the permissions it needs, and the version `v0.0.6`, the first release planned to contain this fix.

## Decisions

- **Install from the action's checkout, not from a package registry.** Agtoosa is published on GitHub Releases only, and this keeps the action and the engine at the same version.
- **Test on a Node fixture.** It is the case that fails today, and it needs no Python project file.
- **Not in scope:** listing the action on the GitHub Marketplace.

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Workflow inputs to shell | Elevation of privilege: a crafted base ref runs a command | Inputs are passed as environment variables and quoted; none is pasted into the script |
| GitHub token | Information disclosure: the token appears in a process list or log | The token is read from the environment only and is never printed |
| Pull request from a fork | Elevation of privilege: untrusted code runs with a write token | The caller's project is never installed or run; the documented workflow uses `pull_request`, not `pull_request_target` |
| All | Spoofing | not applicable: GitHub authenticates the workflow and its token |
| Action source | Tampering: a moved tag changes the code that runs | The documentation shows a release tag and says a commit hash can be pinned instead |
| All | Repudiation | not applicable: GitHub keeps the run log |
| Runner | Denial of service | not applicable: the job runs on the caller's own runner and time limit |

Logging: the job log shows the base ref, file count and verdict, never the token. No tracing or metrics are added.

## 3. Tasks

- [x] **Task 1.1**: Report the verdict to GitHub. **Do:** in `cmd_ci_review()`, when the environment variable `GITHUB_OUTPUT` is set, append the line `verdict=<APPROVED, WARNING or BLOCKED>` to that file before returning, whatever the exit code is. **Change only:** `agtoosa/cli/lifecycle_cmd.py`, `tests/test_github_action.py`. **Leave alone:** the printed text, the exit codes and the PR comment. **Test:** create the new test file; run the command with a temporary output file for an approved and a blocked project, and once without the variable. **Done when:** `python -m pytest tests/test_github_action.py -q` passes. (AC-3)
- [x] **Task 1.2**: Make the action independent of the caller. **Do:** install with `python -m pip install "$ACTION_PATH"`, where the step's `env:` sets `ACTION_PATH` from the GitHub expression `github.action_path`. Run the installed `agtoosa` command instead of `python -m`, so a folder named agtoosa in the caller's repository is never imported. Pass every input through `env:` and use it only as a quoted shell variable. Remove `--github-token`; the command already reads `GITHUB_TOKEN`. **Change only:** `action.yml`, `tests/test_github_action.py`. **Leave alone:** input and output names and their defaults. **Test:** read the file as text; check that no `run:` block contains a GitHub expression (a dollar sign followed by two braces), that the install line uses the action path, that `--github-token` and `python -m agtoosa` are gone, and that the `verdict` output still points at the gate step. **Done when:** `python -m pytest tests/test_github_action.py -q` passes. (AC-1, AC-2, AC-4)
- [x] **Task 1.3**: Prove it on a project that is not Agtoosa. **Do:** add a job that checks this repository out into the folder `action`, then creates two git repositories with one commit each: `node-clean`, where `b.js` imports `a.js`, and `node-cycle`, where they import each other. Each has only `package.json`, `a.js` and `b.js`. Run `uses: ./action` on each with `base-ref: HEAD` and `post-comment: 'false'`. Let the second continue on error, then fail the job unless the first is APPROVED and the second failed with BLOCKED. **Change only:** `.github/workflows/agtoosa-ci-gate.yml`, `tests/test_github_action.py`. **Leave alone:** the existing `architecture-review` job, which proves `uses: ./`. **Test:** check that the workflow text holds the new job and both expected verdicts. The real proof is the job itself passing on the pull request; if the verdict is empty after the failing step, stop and report it. **Done when:** `python -m pytest tests/test_github_action.py -q` passes. (AC-1, AC-2, AC-3)
- [x] **Task 1.4**: Give people a workflow to copy. **Do:** after the sentence about the action, add one complete workflow: `pull_request` trigger, checkout with `fetch-depth: 0`, permissions `contents: read`, `pull-requests: write` and `issues: write`, and `uses: sky2464/Agtoosa@v0.0.6`. Add one sentence saying a commit hash can be used instead of the tag. **Change only:** `docs/power-users.md`, `tests/test_github_action.py`. **Leave alone:** the gate explanation added by DEV-317. Do not create the tag or a release. **Test:** check that the example has the trigger, history setting, permissions and version, and does not use `pull_request_target`. **Done when:** `python -m pytest tests/test_github_action.py -q` passes. (AC-5)

## 4. Dependencies

- DEV-317: both stories edit `docs/power-users.md`, so build that one first.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/cli/lifecycle_cmd.py`: `cmd_lifecycle_ship`, `cmd_ci_check`, `cmd_benchmark_run`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_cli_ci_benchmark_and_run` in `tests/test_benchmark.py`, `promote` in `tests/test_instructions_memory.py`, `test_lifecycle_review_persists_metadata` in `tests/test_playbook_sync.py` and 4 more
- `agtoosa/workflow/project_manager.py`: `run_action`, `normalize_github`, `check_limits`
  - Called by: `_project_manager_step` in `agtoosa/cli/ops_cmds.py`, `_events` in `agtoosa/cli/plan_cmds.py`, `_act` in `agtoosa/cli/plan_cmds.py`
  - Tests: `test_normalize_github_maps_pulls_and_runs` in `tests/test_project_manager.py`, `test_gated_actions_become_decision_cards_and_are_never_run` in `tests/test_project_manager.py`, `test_drafts_are_written_to_files_and_unknown_actions_are_refused` in `tests/test_project_manager.py` and 1 more
- `agtoosa/security/safe_git.py`: `check_ref`, `safe_clone`
  - Called by: `_fetch_or_update_git_repo` in `agtoosa/federation/manager.py`, `run_scan` in `agtoosa/workflow/scan.py`
  - Tests: `test_safe_clone_disables_hooks_and_never_runs_for_refused_urls` in `tests/test_scan_safety.py`
- `agtoosa/parser/scanner.py`: `scan_workspace_report`
  - Called by: `run_scan` in `agtoosa/workflow/scan.py`
  - Tests: `test_hostile_tree_is_skipped_with_counted_reasons` in `tests/test_scan_safety.py`, `test_symlink_loop_terminates` in `tests/test_scan_safety.py`, `test_limits_stop_the_scan_and_say_why` in `tests/test_scan_safety.py`
- `agtoosa/core/agent_rules.py`: `install_claude_md`, `imports_agents`, `install_all`
  - Called by: `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py`, `_handle_post` in `agtoosa/graph/server.py`, `extract_graph_data` in `agtoosa/graph/visualizer.py` and 5 more
  - Tests: `test_fresh_installation_all_targets` in `tests/test_agent_rules.py`, `test_non_destructive_preservation_of_existing_instructions` in `tests/test_agent_rules.py`, `test_old_managed_rules_are_replaced_and_user_text_is_kept` in `tests/test_existing_project.py` and 6 more

## Approval

- 2026-12-25: approved by Navid (spec 411325f69294), recorded by an agent

## Evidence

- 2026-12-25 Task 1.1: `python -m pytest -q tests/test_github_action.py tests/test_ci_gate.py` passed (exit 0)
- 2026-12-25 Task 1.2: `python -m pytest -q tests/test_github_action.py tests/test_ci_gate.py` passed (exit 0)
- 2026-12-25 Task 1.3: `python -m pytest -q tests/test_github_action.py tests/test_ci_gate.py` passed (exit 0)
- 2026-12-25 Task 1.4: `python -m pytest -q tests/test_github_action.py tests/test_ci_gate.py` passed (exit 0)
