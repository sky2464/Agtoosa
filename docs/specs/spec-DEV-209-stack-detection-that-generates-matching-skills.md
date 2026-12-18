# DEV-209: Stack detection that generates matching skills

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#65](https://github.com/sky2464/Agtoosa/issues/65)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa skills detect|generate` detects the stacks in a repository and installs matching skills.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Python, Node, React, TypeScript, Go, Rust, Java, Docker, Terraform, Django and FastAPI are detected from manifests.
- **AC-2**: Generated skills are plain markdown under .agtoosa/skills and are journaled for undo.
- **AC-3**: A dry run writes nothing.

## 3. Tasks

- [x] **Task 209.1**: Detect stacks
- [x] **Task 209.2**: Select base and stack skills
- [x] **Task 209.3**: Generate command
- [x] **Task 209.4**: Tests

---

## 5. Delivered

Docs: docs/setup-tools.md. Tests: tests/test_setup.py.
