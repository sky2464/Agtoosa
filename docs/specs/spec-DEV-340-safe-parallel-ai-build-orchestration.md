# DEV-340: Safe parallel AI build orchestration

> **Cycle:** DEV-340  
> **Wave:** 11 (see Master-Plan queue)  
> **Status:** 📝 Planned  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#275](https://github.com/sky2464/Agtoosa/issues/275)  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Kiro-style tools turn a spec into a task list with dependencies and run several agents on it at once. AgToosa has the parts (DEV-236 `work_packages.py`: ownership `validate`, graph-aware `parallel_issues`, wave `order`, worktree `create|status|merge`, sequential fallback). The lifecycle does not use them yet. `/ag-plan` never writes a work-package DAG, so no spec in `docs/specs/` declares one. `build_loop.py` builds one task at a time and never opens a lane. The Master-Plan queue orders stories but does not say whether two of them can run together.

**Legacy review (AgToosa-legacy @ 3f0ea7a):**

| Legacy doc | What it did well (keep) | What it lacked (fix here) |
|---|---|---|
| `docs/AgToosa_Orchestration.md` | Step 0 capability inventory; lane plan algorithm with a parallel gate plus an ownership gate (disjoint `owned_files` in each wave); Terminal Evidence for each lane; only the orchestrator writes the Master-Plan; one exact sequential-fallback line | Everything was agent-instructed. There was no runtime, no checker, and the "swarm runtime" was out of scope (ADR-003) |
| `docs/AgToosa_Worktree.md` | Worktrees only for M+ stories with 2 or more packages; sibling path `../<repo>-<package_id>`; never copies `.env` or secrets; checks each branch (clean status plus the package `verification` command) before merging in `merge_order`; cleanup only after acceptance; WorktreeDecision / Hint / IntegrationCheck records | Every git step was manual. Overlap meant overlapping file globs only, so packages coupled through imports or calls still counted as parallel-safe |
| `docs/AgToosa_Specialists.md` | Opt-in role agents (research, plan, build, check) on model tiers; role agents never write the Master-Plan; reserved `agtoosa-*` ids | Lanes did not carry model tier or role routing |
| `docs/SPEC-FORMAT.md` §3.4 | Work Package DAG table: `package_id`, `depends_on`, `wave`, `owned_files`, `verification`, `merge_order` | Nothing checked the table at plan time or used it at build time |

**Improvement:** keep the legacy contract, make the engine enforce it, and use the code graph rather than file globs alone to decide whether packages can run in parallel.

**Already in AgToosa (reuse, do not duplicate):** `agtoosa/workflow/work_packages.py` (DEV-236), `dispatch.py`, `handoff.py`, the `agtoosa lane` CLI (`cli/delivery_cmds.py`), the Kiro adapter (DEV-212), and interchange (DEV-240).

---

## 2. Scope

**In scope**

1. **Work-package DAG in specs.** `/ag-plan` writes a `## Work Packages` table into every spec it creates or updates. Columns: `id`, `depends_on`, `owned_files`, `verification`, `role` (research/plan/build/check), `tier` (small/medium/large). The wave and merge order come from `order()`, so authors never write them by hand. One package means sequential, with no extra steps.
2. **Plan-time gate.** `agtoosa plan check-parallel <story>` runs `validate` and `parallel_issues` against the current graph. If file globs overlap, the spec is rejected. If packages overlap only through the graph, or a scope cannot be resolved, they stay valid but are forced into different waves, and the spec records why. `/ag-plan` will not mark a spec build-ready while this check fails.
3. **Parallel build.** `agtoosa build --parallel <story>` (and `/ag-build --parallel`) does the following:
   - Step 0 inventory: can the host delegate, can git use worktrees (`can_use_worktrees`), is the main tree clean.
   - For each wave, creates one lane per package (`../<repo>-<story>-<wp>`, branch `lane/<story>/<wp>`) and writes a per-lane handoff pack (spec excerpt, owned files, verification command, role/tier). It copies no secrets or untracked files.
   - Runs the agents itself when the host supports subagents. Otherwise it prints the handoff packs, and the user or the host starts the agents.
   - Gates each lane before it merges: clean status, the package `verification` command, an **ownership audit** (the lane diff must stay inside `owned_files`), then `agtoosa graph build` and `agtoosa ci review --base-ref <wave-base>` in that lane.
   - Merges in `merge_order`, then rebuilds the graph and runs `agtoosa review --strict` on the main tree before the next wave starts.
   - Writes a Terminal Evidence record for each lane to the delivery log.
4. **Fallback.** If any gate fails, or the host cannot run agents in parallel, or worktrees are unavailable, the wave falls back to sequential. The run logs one exact line: `Parallel lanes ran sequentially: <reason>.` A failed lane is kept for inspection and never merged.
5. **Single writer.** Only the orchestrator updates the Master-Plan and spec checkboxes, after merging. Lanes treat `docs/Master-Plan.md`, `docs/plan/plan.json`, and `docs/specs/` as read-only, and the ownership audit enforces this.
6. **Master-Plan visibility.** The Next Development Queue gains a `Parallel` column (`safe`, `serial: <reason>`, or `n/a`), filled by `agtoosa plan check-parallel --all`. Story-level parallel work (Track A vs Track B) uses the same check across the stories' combined package scopes.
7. **Kiro interchange.** DEV-240 import/export maps Kiro `tasks.md` items and their dependencies to and from the Work Packages table.

**Out of scope**

- A hosted orchestrator or long-running supervisor process. Each run is bounded by one command.
- Automatic conflict resolution. A merge conflict aborts the run (the existing `LaneError`), and the wave falls back to sequential.
- Removing worktrees without being told to. Cleanup stays behind `--cleanup` and runs only after the merge succeeds.

---

## 3. Acceptance Criteria

- **AC-1**: `/ag-plan` writes a Work Packages table. `agtoosa plan check-parallel` rejects overlapping `owned_files` and names both packages and the path.
- **AC-2**: Two packages that do not share files but are coupled in the graph (A imports a symbol B edits) go into separate waves. The spec and the log both record the reason from `conflict_reason`.
- **AC-3**: Two packages that are disjoint and not coupled build in separate worktrees in the same wave, merge in `merge_order`, and leave `agtoosa review --strict` green on the main tree.
- **AC-4**: A lane that edits a file outside its `owned_files` fails the ownership audit, is not merged, and its worktree is kept.
- **AC-5**: A lane whose `verification` command or `agtoosa ci review` fails is not merged. Later waves do not start, and the run reports which packages merged so far.
- **AC-6**: With no worktree support, a dirty main tree, or a host that cannot delegate, the run falls back to sequential automatically and logs the exact fallback line.
- **AC-7**: Lanes never write `docs/Master-Plan.md`, `docs/plan/plan.json`, or `docs/specs/`. Only the orchestrator updates status, and only after merging.
- **AC-8**: No `.env` file, credentials, or untracked file is copied into a lane. Handoff packs contain paths only, with secrets redacted by `core/security.py`.
- **AC-9**: The Master-Plan queue shows a `Parallel` column, and `agtoosa next` uses it to suggest stories that can run together.
- **AC-10**: A Kiro `tasks.md` round-trips through the Work Packages table without losing dependencies.

---

## 4. Design Notes

- Lives in Tier 2 `agtoosa/workflow/` (`parallel_build.py`, which uses `work_packages.py` and `build_loop.py`). The CLI goes in Tier 1 `cli/delivery_cmds.py`. Nothing in `core/` imports workflow code.
- The ownership audit uses `git diff --name-only <wave-base>...lane/<story>/<wp>` matched with `work_packages.owns`.
- Each lane rebuilds the graph in its own worktree, so lanes do not compete for the main tree's `.agtoosa/graph.db`.
- Role and tier map to host models through the DEV-236 specialist routing. Values are tier names, never model IDs.

---

## 5. Work Packages

| id | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|
| WP-1 | — | `agtoosa/workflow/work_packages.py`, `agtoosa/workflow/spec_*.py`, `tests/test_work_packages_spec.py` | `python -m pytest tests/test_work_packages_spec.py -q` | build | medium |
| WP-2 | WP-1 | `agtoosa/workflow/parallel_build.py`, `tests/test_parallel_build.py` | `python -m pytest tests/test_parallel_build.py -q` | build | large |
| WP-3 | WP-2 | `agtoosa/cli/delivery_cmds.py`, `tests/test_delivery.py` | `python -m pytest tests/test_delivery.py -q` | build | medium |
| WP-4 | WP-1 | `agtoosa/workflow/interchange.py`, `tests/test_interchange.py` | `python -m pytest tests/test_interchange.py -q` | build | medium |
| WP-5 | WP-3 | `agtoosa/workflow/next_router.py`, `docs/delivery.md`, `tests/test_next_router.py` | `python -m pytest tests/test_next_router.py -q` | build | small |

WP-2 and WP-4 can run in the same wave if `check-parallel` reports no graph coupling.

---

## 6. Tasks

- [ ] T1 (WP-1): Parse and write the Work Packages table; add `plan check-parallel` (AC-1, AC-2).
- [ ] T2 (WP-2): Wave runner with lane creation, handoff packs, gates, the ownership audit, and the merge loop (AC-3 to AC-8).
- [ ] T3 (WP-3): `build --parallel` CLI and `/ag-build --parallel` adapter wording (AC-3, AC-6).
- [ ] T4 (WP-4): Kiro `tasks.md` mapping (AC-10).
- [ ] T5 (WP-5): Master-Plan `Parallel` column and `agtoosa next` suggestions; docs (AC-9).

---

## 7. Dependencies

DEV-236 (work packages, lanes), DEV-212 (Kiro adapter), DEV-240 (interchange), DEV-225 (`agtoosa next`).
