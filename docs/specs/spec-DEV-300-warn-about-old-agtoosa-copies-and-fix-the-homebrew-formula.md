# DEV-300: Warn about old Agtoosa copies and fix the Homebrew formula

> **Cycle:** DEV-300  
> **Status:** Planned  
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

- [ ] **Task 1.1**: Add the other-copy check to install.sh and install.ps1
- [ ] **Task 1.2**: Correct Formula/agtoosa.rb in this repo
- [ ] **Task 1.3**: Draft the tap change and ask the owner before publishing it

## 4. Dependencies

- None recorded.
