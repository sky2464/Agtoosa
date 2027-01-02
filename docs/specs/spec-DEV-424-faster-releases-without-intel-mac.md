# DEV-424: Faster releases without the Intel Mac build

> **Cycle:** DEV-424  
> **Status:** Build-ready  
> **Target version:** 0.1.9  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Releases wait longest for the `macos-15-intel` runner queue in `release-binaries.yml`.
- `homebrew.yml` installs the committed formula on `macos-latest`, one more macOS runner per formula change.
- `find_root` in `agtoosa/core/safe_write.py` stops at any folder holding `.agtoosa/`, so once `~/.agtoosa` exists, a write outside a Git project treats the home folder as the project.

### Asked and answered

- **Q1**: Keep the Intel Mac build? — **Answer:** "no need for mac intel" (Navid, 2027-01-01)
- **Q2**: Approve DEV-424 and build all tasks? — **Answer:** "Approve DEV-424 as written and build all tasks" (Navid, 2027-01-01)

### Assumptions

- **Assumptions accepted by the person:** "Approve DEV-424 as written and build all tasks" (Navid, 2027-01-01)
- Intel Mac users install the Python package; Homebrew on Intel Macs is no longer supported.
- The Homebrew install check may run on Linux (Linuxbrew) with the `linux-x86_64` archive.

## 1. Goal Contract

- Outcome: a release needs no Intel Mac runner, the Homebrew check needs no macOS runner, and the home folder is never picked as a project root
- Success proof: workflow and formula tests assert the three targets; a `find_root` regression test covers `~/.agtoosa`

## 2. Acceptance Criteria

- **AC-1**: The release builds, verifies and attaches only `darwin-arm64`, `linux-x86_64` and `windows-x86_64` binaries
- **AC-2**: The generated and committed Homebrew formula list only the Apple Silicon Mac and Linux archives, and the ship gate no longer requires `darwin-x86_64`
- **AC-3**: The Homebrew formula install check runs on `ubuntu-latest`
- **AC-4**: `find_root` does not return the user's home folder because of `~/.agtoosa`; a file outside any Git project resolves to its own folder
- **AC-5**: Release docs describe three binaries

## 3. Tasks

- [x] **Task 1.1**: Do: Drop the Intel Mac target. Change only: `.github/workflows/release-binaries.yml`, `scripts/generate_homebrew_formula.py`, `Formula/agtoosa.rb`, `agtoosa/workflow/ship_phase.py`, `docs/releasing.md`, `tests/test_release_workflow.py`, `tests/test_distribution.py`, `tests/test_other_copies.py`, `tests/test_update_homebrew_tap.py`. Test: release, formula and ship tests pass. Done when: `python -m pytest -q tests/test_release_workflow.py tests/test_distribution.py tests/test_other_copies.py tests/test_update_homebrew_tap.py` passes. Criteria: AC-1, AC-2, AC-5.
- [x] **Task 1.2**: Do: Run the Homebrew install check on Linux. Change only: `.github/workflows/homebrew.yml`, `tests/test_distribution.py`. Test: a workflow test asserts `runs-on: ubuntu-latest` and that Linuxbrew is set up. Done when: `python -m pytest -q tests/test_distribution.py` passes. Criteria: AC-3.
- [x] **Task 1.3**: Do: Skip the home folder in `find_root`. Change only: `agtoosa/core/safe_write.py`, `tests/test_verified_core_a.py`. Test: with a fake home holding `.agtoosa/`, a file in a subfolder resolves to that subfolder; a real project root is still found. Done when: `python -m pytest -q tests/test_verified_core_a.py` passes. Criteria: AC-4.

## 4. Dependencies

- None recorded. Independent of DEV-419 to DEV-422.

## Approval
- 2027-01-01: approved by Navid (spec b7338b6d1fb5), recorded by an agent
