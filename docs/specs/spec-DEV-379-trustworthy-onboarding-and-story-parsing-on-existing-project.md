# DEV-379: Trustworthy onboarding and story parsing on existing projects

> **Cycle:** DEV-379  
> **Status:** Build-ready  
> **Target version:** 0.0.10  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Running the 0.0.7 installer with `--onboard` on DreamToosa on 2026-12-31 exposed every problem below; each was reproduced and traced to code.
- `agtoosa setup` already records a transaction that can be taken back. `agtoosa onboard` did not use it.

### Asked and answered

- Nothing recorded yet.

### Assumptions

- **Assumptions accepted by the person:** "Do everything else and release //ag-ship  next release"
- The one-line installer now installs the newest release; `--main` keeps the old behavior. `agtoosa update` already works this way (DEV-337).
- Older AgToosa hooks in `.claude/settings.json` are reported, never deleted.
- `agtoosa plan check` on an empty plan warns and still exits 0, so existing CI jobs do not start failing.
- The public Homebrew tap is a separate repository and stays out of scope.

## 1. Goal Contract

- Outcome: Onboarding an existing project reads every story in it, reports exactly what it changed, and says ready only when it is.
- Success proof: `python -m pytest tests/test_existing_project_results.py tests/test_bootstrap_windows.py -q` passes, and the new build reads all seven DreamToosa specs.

## 2. Acceptance Criteria

- **AC-1**: Story ids with a letter, such as DEV-005a, are read, sorted and found by `spec`, `next`, `status`, `release` and `plan sync`, and `next` and `status plan` agree about them.
- **AC-2**: `# Spec — DEV-002: Title` headings and `- **Status:**` lines are read, and example specs in `docs/legacy` and `fixtures` folders are not listed as stories.
- **AC-3**: Readiness fails and names each spec it cannot read, `plan check` does not call an empty plan valid, and `ci review` prints its findings and does not ask to index an empty file.
- **AC-4**: Readiness, doctor and onboarding report a docs folder that git tracks in another case, with the commands that fix it.
- **AC-5**: Onboarding reports new, changed, unchanged and removed setup files, can put them back, names older hooks and instruction problems, and offers dispatch presets as one choice.
- **AC-6**: The installers install the newest release after checking its SHA-256 unless `--main` or `--ref` is given, and change nothing when the newest release cannot be found.

## 3. Tasks

- [x] **Task 1.1**: Do: read lettered story ids and older headings everywhere, and skip example specs. Change only: `agtoosa/core/story_ids.py`, `agtoosa/parser/doc_parser.py`, `agtoosa/workflow/plan_sync.py`, `agtoosa/workflow/plan_health.py`, `agtoosa/workflow/plan_overview.py`, `agtoosa/workflow/next_router.py`, `agtoosa/cli/commands/project.py`, `agtoosa/cli/delivery_cmds.py`, `agtoosa/core/evidence.py`, `agtoosa/graph/project_graph.py`, `agtoosa/parser/project_records.py`, `agtoosa/parser/rationale.py`, `agtoosa/workflow/build_loop.py`, `agtoosa/workflow/debug_qa.py`, `agtoosa/workflow/devtools.py`, `agtoosa/workflow/dispatch.py`, `agtoosa/workflow/dispatch_recovery.py`, `agtoosa/workflow/handoff.py`, `agtoosa/workflow/issue_sync.py`, `agtoosa/workflow/plan_io.py`, `agtoosa/workflow/plan_merge.py`, `agtoosa/workflow/plan_report.py`, `agtoosa/workflow/plan_rules.py`, `agtoosa/workflow/planning.py`, `agtoosa/workflow/project_manager.py`, `agtoosa/workflow/release_plan.py`, `agtoosa/workflow/revert.py`, `agtoosa/workflow/run_view.py`, `agtoosa/workflow/ship_phase.py`, `agtoosa/workflow/spec_authoring.py`, `agtoosa/workflow/spec_drift.py`, `agtoosa/workflow/spec_model.py`, `agtoosa/workflow/spec_quality.py`, `agtoosa/workflow/studio_data.py`, `agtoosa/workflow/tracker.py`, `agtoosa/workflow/verify.py`. Leave alone: how new ids are numbered. Test: `tests/test_existing_project_results.py`. Done when `python -m pytest tests/test_existing_project_results.py -q` passes (AC-1, AC-2).
- [x] **Task 1.2**: Do: make readiness, doctor, plan check and CI review say what is wrong. Change only: `agtoosa/workflow/project_layout.py`, `agtoosa/workflow/intake.py`, `agtoosa/workflow/doctor.py`, `agtoosa/cli/plan_cmds.py`, `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/review/intelligence.py`. Leave alone: the other review rules. Test: `tests/test_existing_project_results.py`. Done when `python -m pytest tests/test_existing_project_results.py -q` passes (AC-3, AC-4).
- [x] **Task 1.3**: Do: record onboarding in a setup transaction and report its changes. Change only: `agtoosa/workflow/onboard.py`, `agtoosa/cli/onboard_cmd.py`, `agtoosa/cli/commands/onboarding.py`. Leave alone: which files setup writes. Test: `tests/test_existing_project_results.py`. Done when `python -m pytest tests/test_existing_project_results.py tests/test_onboard.py -q` passes (AC-5).
- [x] **Task 1.4**: Do: install the newest release by default. Change only: `install.sh`, `install.ps1`, `docs/install.md`, `tests/test_bootstrap_windows.py`. Leave alone: the checksum check. Test: `tests/test_bootstrap_windows.py`. Done when `python -m pytest tests/test_bootstrap_windows.py -q` passes (AC-6).

## 4. Dependencies

- None recorded.

## Approval

- 2026-12-31: approved by Perplexity (spec 85d4f363de26), recorded by an agent
- 2026-12-31: approved by Perplexity (spec 7f7d7b99e8ff), recorded by an agent

## Amendments

- 2026-12-31: Name every module that matches story ids, so each changed file has an owner (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_existing_project_results.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest -q tests/test_existing_project_results.py` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest -q tests/test_existing_project_results.py tests/test_onboard.py` passed (exit 0)
- 2026-12-31 Task 1.4: `python -m pytest -q tests/test_bootstrap_windows.py` passed (exit 0)
