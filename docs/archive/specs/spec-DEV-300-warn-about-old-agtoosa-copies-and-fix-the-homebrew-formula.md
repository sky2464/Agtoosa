# DEV-300: Warn about old Agtoosa copies and fix the Homebrew formula

> **Cycle:** DEV-300  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

A machine with earlier installs keeps them. On 2026-12-23 one had a Homebrew copy reporting 1.0.0, which looks newer than the current 0.0.4, and a pipx copy whose Python no longer exists. `Formula/agtoosa.rb` in this repo also says 1.0.0 and has placeholder checksums.

Found while dogfooding the install on 2026-12-23.

---

## 1. Goal Contract

- Outcome: A user never mistakes an old or broken copy for the installed one
- Success proof: Tests show the installer and version output naming other copies, and the formula matching the latest release

## 2. Acceptance Criteria

- **AC-1**: install.sh warns about each other agtoosa on PATH and any broken pipx install, with its path and version and the command to remove it, and removes nothing itself
- **AC-2**: install.ps1 gives the same warning on Windows
- **AC-3**: Formula/agtoosa.rb names an existing release with real checksums, or is removed from the install docs
- **AC-4**: Updating the public Homebrew tap happens only after the owner approves it (issue 27)

## 3. Tasks

- [x] **Task 1.1**: Add the other-copy check in `agtoosa/workflow/other_copies.py`, show it from `agtoosa version` (`agtoosa/cli/main.py`), and have `install.sh` and `install.ps1` run that command after installing (AC-1, AC-2)
- [x] **Task 1.2**: Correct `Formula/agtoosa.rb` and `scripts/generate_homebrew_formula.py` in this repo (AC-3)
- [x] **Task 1.3**: Draft the tap change and ask the owner before publishing it

## 4. Dependencies

- None recorded.

## Approval

- 2026-12-23: requested by Navid in chat
- 2026-12-23: approved by Navid (spec ea4dbeb54350)

## Evidence

- 2026-12-23 Tasks 1.1 and 1.2: `python -m pytest -q tests/test_other_copies.py tests/test_distribution.py` passed (exit 0). The Windows script was not run on Windows.
- 2026-12-23 Task 1.3: asked the owner in the project; nothing is published until they approve. The tap `sky2464/homebrew-agtoosa` still names a `v1.0.0` tag that does not exist. The proposed change is to replace its `Formula/agtoosa.rb` with the one in this repo.
