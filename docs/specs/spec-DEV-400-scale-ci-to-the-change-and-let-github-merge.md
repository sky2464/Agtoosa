# DEV-400: Scale CI to the change and let GitHub merge

> **Cycle:** DEV-400  
> **Status:** Build-ready  
> **Target version:** 0.1.3  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Every pull request runs the full suite four times. Windows takes 7m55s and decides the total; the Linux jobs take about 2 minutes. A one-file Homebrew pull request waited 8 minutes.
- Many tests read `docs/`, `README.md` and `Formula/`, so a documentation-only change still needs a test run.
- `main` has no required checks and auto-merge is off, so an agent has to wait for CI and decide by itself.
- A release needs a successful full run of `pytest.yml` on the push to `main`.
- `agtoosa-pr-heal.yml` pushes with the default token, which starts no checks. With required checks that would leave the pull request waiting.

### Asked and answered

- **Q1**: Which of the six proposed changes should be built? **Answer:** do them all

### Assumptions

- **Assumptions accepted by the person:** "do them all", in reply to the written proposal
- "Light" means one full Linux run, not skipped tests. A push to `main` always runs everything.
- Anything the scope script cannot work out runs the full set.
- Administrators are not locked out of `main`; the skill already forbids bypassing protection.

## 1. Goal Contract

- Outcome: A documentation-only change gets its verdict from one Linux run, a code change waits less for Windows, and GitHub merges only when the required checks pass
- Success proof: Live runs on GitHub: a code change that runs every job, then a documentation-only commit on the same pull request that runs one Linux job, and a merge made by GitHub.

## 2. Acceptance Criteria

- **AC-1**: A pull request whose changes are all in `docs/`, `Formula/` or top-level Markdown runs the whole suite once on Linux and skips the other test jobs. Any other file, any error and every push to `main` runs all jobs.
- **AC-2**: A commit added to a pull request is compared with the newest earlier commit of that pull request whose test run succeeded, so archiving a story after a green run is a light run. With no such commit the whole pull request is compared.
- **AC-3**: Windows runs the whole suite in parallel shards. Every test file is in exactly one shard, and a new file needs no list to be updated.
- **AC-4**: One check named `Tests passed` is green only when every job that should have run succeeded. A failed, cancelled or wrongly skipped job makes it red. A newer commit cancels the older run of the same pull request, never a run on `main`.
- **AC-5**: `main` requires `Tests passed`, `Verify Architectural Invariants` and `verify`, and auto-merge is on. The workflow that refreshes open pull requests leaves alone those that already merge cleanly when it has no token that starts checks.

## 3. Tasks

- [x] **Task 1.1**: Do: Write the script that decides between a light and a full run and splits test files into shards. Change only: `scripts/ci_scope.py`, `tests/test_ci_scope.py`. Leave alone: the package. Test: each path kind, deletion and rename out of the package, earlier green commit, failed lookup, and shards that cover every file once. Done when: `python -m pytest -q tests/test_ci_scope.py` passes. Criteria: AC-1, AC-2, AC-3.
- [x] **Task 2.1**: Do: Use it in the test workflow, add the `Tests passed` job and cancel superseded runs. Change only: `.github/workflows/pytest.yml`, `tests/test_ci_scope.py`, `tests/test_bootstrap_windows.py`, `tests/test_windows_portability.py`. Leave alone: the release gate. Test: the workflow text and the verdict for each job result. Done when: `python -m pytest -q tests/test_ci_scope.py tests/test_bootstrap_windows.py tests/test_windows_portability.py tests/test_release_workflow.py` passes. Criteria: AC-1, AC-3, AC-4.
- [x] **Task 3.1**: Do: Keep the refresh workflow from removing checks, document the required checks, then switch on branch protection and auto-merge. Change only: `.github/workflows/agtoosa-pr-heal.yml`, `docs/merge-driver.md`, `AGENTS.md`, `tests/test_ci_scope.py`. Leave alone: the merge driver. Test: the workflow text; the repository settings read back from GitHub. Done when: `python -m pytest -q tests/test_ci_scope.py tests/test_plan_merge.py` passes. Criteria: AC-5.

## Threat model (STRIDE)

| Boundary | Threat | Control |
|---|---|---|
| Changed file list | Tampering | Git compares commits without rename detection, so code moved into `docs/` still counts as a code change. |
| Earlier green run | Spoofing | Only commits that are ancestors of this head count, and GitHub reports their result. |
| Workflow token | Elevation of privilege | The test workflow gets read access only. |
| Skipped jobs | Repudiation | `Tests passed` checks each job against the scope and fails on an unexpected skip. |

## 4. Dependencies

- After DEV-399, whose `ag-ship` steps rely on the light run and on auto-merge.

## Approval

- 2026-12-31: approved by Navid (spec 4f4e8c3a6ed3), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_ci_scope.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_ci_scope.py tests/test_bootstrap_windows.py tests/test_windows_portability.py tests/test_release_workflow.py` passed (exit 0)
- 2026-12-31 Task 3.1: `python -m pytest -q tests/test_ci_scope.py tests/test_plan_merge.py` passed (exit 0)
