# DEV-299: Onboarding says what it changed and what is left

> **Cycle:** DEV-299  
> **Status:** Planned  
> **Type:** story

---

## Problem Statement

Onboarding edits tracked agent files, installs git hooks and leaves `[TODO]` placeholders. Its report and the README do not say that the placeholders need filling or that the hooks can block a commit, so readiness reports "Not ready" right after a successful onboard.

Found while dogfooding the install on 2026-12-23.

---

## 1. Goal Contract

- Outcome: A new user knows after onboarding which files and hooks were added and what still needs filling in
- Success proof: Tests on a temp repo show the onboarding report and README naming the placeholders and hooks

## 2. Acceptance Criteria

- **AC-1**: The onboard report lists each context file that still has TODO placeholders
- **AC-2**: The onboard report says which git hooks can block a commit or push, that they apply to all worktrees, and how to skip installing them
- **AC-3**: Readiness fix hints name agtoosa onboard, the command the README uses
- **AC-4**: README section 2 says that onboarding edits agent rule files, installs hooks and leaves placeholders to fill in

## 3. Tasks

- [ ] **Task 1.1**: Extend the onboard report
- [ ] **Task 1.2**: Update the readiness fix hints in agtoosa/workflow/intake.py
- [ ] **Task 1.3**: Update README.md and add tests

## 4. Dependencies

- None recorded.
