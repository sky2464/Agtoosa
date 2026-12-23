# Plan Health Queue Rows Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `agtoosa status plan` reports finished stories left in a queue table and never shows 100 while a check fails.

**Architecture:** `parse_plan` learns each table's header and flags queue rows. The consistency factor checks those rows, and `health` caps the score.

**Tech Stack:** Python 3.11+, standard library, pytest.

**Spec:** `docs/superpowers/specs/2026-12-23-plan-health-queue-rows-design.md`

## Global Constraints

- No new runtime dependencies.
- Do not edit `docs/Master-Plan.md`, `docs/specs/` or any approval or evidence.
- Code changes stay in `agtoosa/workflow/plan_health.py` and `tests/test_platform_tools.py`.
- Run Python from this worktree with `/Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m ...` (there is no local `.venv`; `-m` makes the worktree's code win).
- Commit messages carry no AI attribution.

## Review Focus

- A queue row whose title starts with a status word ("Delivered reports"): the title is not a status.
- A queue table followed by a table with a Status column: the queue flag does not carry over.
- A bold header (`**Story**`, `**Spec**`): still recognised as a queue table.
- A grouped queue row (`DEV-001, DEV-002`): each finished story is reported.
- A queue row with no spec file: skipped here, without error.

---

### Task 1: Count finished stories left in the queue

**Files:**
- Modify: `agtoosa/workflow/plan_health.py` (`DONE_WORDS`, `parse_plan`, `factor_consistency`, `health`)
- Test: `tests/test_platform_tools.py` (after the existing plan health tests)

**Interfaces:**
- Produces: each row from `parse_plan(root)` gains `"queued": bool`. No signature changes.

- [ ] **Step 1: Write the failing tests**

```python
QUEUE = "| # | Story | Title | Spec |\n|---|---|---|---|\n"
DONE = "| Story | Title | Status | Spec |\n|---|---|---|---|\n"


def _tables(root, plan, specs):
    (root / "docs/specs").mkdir(parents=True)
    (root / "docs/Master-Plan.md").write_text("# Plan\n\n" + plan)
    for sid, status in specs.items():
        (root / f"docs/specs/spec-{sid}-x.md").write_text(f"# {sid}\n\n> **Status:** {status}\n")


def _consistency(root):
    return ph.factor_consistency(root, ph.parse_plan(root))


@pytest.mark.parametrize("status", ["✅ Done (all)", "Delivered"])
def test_queued_row_with_finished_spec_is_reported(tmp_path, status):
    _tables(tmp_path, QUEUE + "| 1 | DEV-001 | t | — |\n", {"DEV-001": status})
    factor = _consistency(tmp_path)
    assert factor.value == 0.0
    assert factor.items[0]["item"].startswith("DEV-001: still queued, spec says '")


def test_queued_rows_with_open_or_missing_specs_pass(tmp_path):
    rows = "| 1 | DEV-001 | Delivered reports | — |\n| 2 | DEV-002 | t | — |\n"
    _tables(tmp_path, QUEUE + rows, {"DEV-001": "Build-ready"})
    factor = _consistency(tmp_path)
    assert (factor.value, factor.detail) == (1.0, "1 of 1 statuses agree")


def test_delivered_agrees_on_both_sides(tmp_path):
    _tables(tmp_path, DONE + "| DEV-001 | t | Delivered 2026-12-23 | — |\n", {"DEV-001": "Delivered"})
    assert _consistency(tmp_path).value == 1.0


def test_queue_flag_follows_each_table_header(tmp_path):
    bold = "| # | **Story** | Title | **Spec** |\n|---|---|---|---|\n| 1 | DEV-001, DEV-002 | t | — |\n"
    _tables(tmp_path, bold + "\n" + DONE + "| DEV-003 | t | Done | — |\n",
            {"DEV-001": "Done", "DEV-002": "Done", "DEV-003": "Done"})
    assert [r["queued"] for r in ph.parse_plan(tmp_path)["rows"]] == [True, True, False]
    assert [i["item"].split(":")[0] for i in _consistency(tmp_path).items] == ["DEV-001", "DEV-002"]


def test_score_is_not_100_while_any_check_fails(tmp_path):
    ids = [f"DEV-{n:03d}" for n in range(1, 61)]
    rows = "".join(f"| {n} | {sid} | t | — |\n" for n, sid in enumerate(ids, 1))
    specs = dict.fromkeys(ids, "Build-ready")
    specs["DEV-001"] = "Done"
    _tables(tmp_path, "| # | Story | Title | Spec | Issue |\n|---|---|---|---|---|\n" + rows.replace("— |", "— | — |"), specs)
    assert ph.health(tmp_path)["score"] == 99
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `/Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m pytest tests/test_platform_tools.py -q`
Expected: the new tests FAIL; existing tests pass.

- [ ] **Step 3: Implement**

- Add `"delivered"` to `DONE_WORDS` and `delivered` to the row status pattern.
- In `parse_plan`, keep the current table's header: the first `|` row after a non-`|` line, lower-cased with `*` removed. A table is a queue when the header has `story` and `spec` and no `status`.
- Every parsed row gets `"queued"`. A queued row's `status` is `""`, so a title cannot be read as one.
- In `factor_consistency`, also check queued rows that have a spec. A finished spec is a mismatch: item `f"{id}: still queued, spec says '{spec_status}'"`, fix `"release it with agtoosa ship {id} --release or move the row out of the queue"`. An open spec counts as agreeing. The unknown detail stays as it is.
- In `health`, cap `score` at 99 when any known factor value is below 1.0.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `/Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m pytest tests/test_platform_tools.py tests/test_verified_workflow_e.py -q`
Expected: PASS

- [ ] **Step 5: Verify on this repository, then run the suite and gate**

Run: `/Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m agtoosa.cli.main status plan`
Expected: score 99; `plan matches specs` lists DEV-272, DEV-275 and DEV-276.

Run: `/Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m pytest -q`
Expected: no failures.

Run: `/Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m agtoosa.cli.main graph build && /Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m agtoosa.cli.main review --strict`
Expected: APPROVED

- [ ] **Step 6: Commit**

```bash
git add agtoosa/workflow/plan_health.py tests/test_platform_tools.py
git commit -m "fix: report finished stories left in the queue in plan health"
```
