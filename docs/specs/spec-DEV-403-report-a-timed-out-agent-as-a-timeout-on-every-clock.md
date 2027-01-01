# DEV-403: Report a timed-out agent as a timeout on every clock

> **Cycle:** DEV-403  
> **Status:** Build-ready  
> **Target version:** 0.1.3  
> **Change:** fix  
> **Type:** quick

---

## 1. Goal Contract

- Outcome: A provider command stopped at its time limit is always reported as a timeout
- Success proof: A test with a clock that never reaches the deadline

## 2. Acceptance Criteria

- **AC-1**: A command that the time limit stopped returns exit code 124 and timed_out, even when the clock has not reached the deadline yet

## 3. Tasks

- [x] **Task 1.1**: Do: Remember that the timer stopped the command and report that. Change only: `agtoosa/workflow/hybrid_agents.py`, `tests/test_hybrid_agents.py`. Leave alone: other failures. Test: a clock that stands still. Done when: `python -m pytest -q tests/test_hybrid_agents.py` passes. Criteria: AC-1.

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.
This list may be out of date: The knowledge graph was built by a different parser version or configuration. Run `agtoosa graph build`.

- `agtoosa/workflow/hybrid_agents.py`: `Provider`, `_RateLimit`, `_command`
  - Called by: `__init__` in `agtoosa/workflow/routed_dispatch.py`, `reserve` in `agtoosa/workflow/routed_dispatch.py`
  - Tests: `external` in `tests/test_hybrid_agents.py`, `test_native_contract` in `tests/test_hybrid_agents.py`, `test_no_egress` in `tests/test_hybrid_agents.py` and 9 more
- `docs/evidence/reference_adapter.py`: `_timed_cli`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/workflow/other_copies.py`: `_reported_version`, `_script_python`, `_removal_command`
  - Called by: `cmd_version` in `agtoosa/cli/main.py`
  - Tests: `_find` in `tests/test_other_copies.py`, `test_broken_pipx_install_is_reported_once_and_kept` in `tests/test_other_copies.py`, `test_windows_wrapper_of_the_running_venv_is_not_another_copy` in `tests/test_other_copies.py`
- `agtoosa/workflow/agent_routing.py`: `Limits`, `AgentProfile`, `AgentRouter`
  - Called by: `__init__` in `agtoosa/workflow/routed_dispatch.py`
  - Tests: `test_rank_explains_automatic_and_overridden_choices` in `tests/test_agent_routing.py`, `test_override_cannot_force_unqualified_agent` in `tests/test_agent_routing.py`, `test_reviewer_requires_known_author_and_distinct_identity` in `tests/test_agent_routing.py` and 6 more
- `agtoosa/workflow/evidence_cohort.py`: `_timed`
  - Called by: nothing outside this file
  - Tests: none found

## Approval

- 2026-12-31: approved by Navid (spec cfdf7729b0aa), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_hybrid_agents.py` passed (exit 0)
