# DEV-305: New specs show the linked code and tests

> **Cycle:** DEV-305  
> **Status:** ✅ Shipped  
> **Type:** story

---

## 1. Goal Contract

- Outcome: A person or AI writing a spec sees which code and tests the project graph links to the request, and can start a spec from a scan suggestion
- Success proof: `tests/test_spec_context.py` passes, and `agtoosa spec new` on a small sample project names the changed file, its caller and its test

## 2. Acceptance Criteria

- **AC-1**: `agtoosa spec new` prints up to 5 linked code files with their direct callers and tests, each with a file path, taken from the local graph using the title, goal, criteria and tasks
- **AC-2**: The same list is saved in the spec under "Linked code (suggested)", marked as a suggestion; it does not make the spec own those files for the drift gate, and only files named in Tasks count
- **AC-3**: With no graph, a stale graph or no match, `spec new` still writes the spec, says why the list is missing or may be out of date, and names the command to run
- **AC-4**: `agtoosa spec new --from-scan <scan id> --item SCAN-n` creates a spec from that scan suggestion with its title, reason and cited file; an unknown scan or item exits 1 and writes nothing
- **AC-5**: `agtoosa spec new --json` returns the list in a `linked` field and keeps every existing field unchanged; `--no-links` skips the lookup

## 3. Tasks

- [x] **Task 1.1**: Pick and format linked code from plain data, with no GraphStore calls (AC-1, AC-2, AC-3) in `agtoosa/workflow/spec_context.py` and `tests/test_spec_context.py`
- [x] **Task 1.2**: Read the graph in the command, print and save the list, add `--no-links` (AC-1, AC-2, AC-3, AC-5) in `agtoosa/cli/spec_cmd.py`, `agtoosa/workflow/spec_authoring.py`, `agtoosa/cli/main.py` and `tests/test_spec_cli.py`
- [x] **Task 1.3**: Start a spec from a scan suggestion (AC-4) in `agtoosa/workflow/spec_context.py`, `agtoosa/cli/spec_cmd.py`, `agtoosa/cli/main.py` and `tests/test_spec_context.py`
- [x] **Task 1.4**: Tell the AI to use the list and update the worked example in `agtoosa/workflow/workflow_skills.py`, `docs/how-it-works.md` and `docs/power-users.md`

## 4. Dependencies

- None recorded.

## Evidence

- 2026-12-24: `tests/test_spec_context.py` covers AC-1 to AC-5
- 2026-12-24: on a sample shop, `agtoosa spec new "Discount codes"` listed `cart_total`, its caller `checkout` and its test `test_total`
- The command tests are in `tests/test_spec_context.py` rather than `tests/test_spec_cli.py`, which covers reading specs

## Approval

- 2026-12-24: approved by Navid, who confirmed in chat that the signing commands were run on their Mac
