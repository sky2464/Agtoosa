# DEV-225: `agtoosa next` — one-phase lifecycle router over Master-Plan and specs

> **Cycle:** DEV-225  
> **Wave:** 1 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#89](https://github.com/sky2464/Agtoosa/issues/89) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

The legacy generator is driven by one command: after init, the user repeats `next` and it specs, builds, tests, reviews, fixes and ships, one phase per call. The Python AgToosa has the verbs (`spec`, `review`, `ship verify`) but nothing that picks the right one.

**Source:** AgToosa-legacy [docs/AgToosa_Next.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Next.md) (legacy `/agtoosa-next`, the command ~90% of users repeat).

**Already in AgToosa (not to be duplicated):** `agtoosa spec` and `ship` read stories from `docs/specs/` and `docs/Master-Plan.md`; there is no router and no concept of an active phase.

---

## 2. Scope

- `agtoosa next` reads `docs/Master-Plan.md` and `docs/specs/` (not GitHub), computes the active story and phase (spec, build, review, ship, idle), prints a one-line banner with rationale, then runs exactly one phase.
- `next dry` previews without running; `next pick` lists backlog candidates by priority/wave when idle; tributaries `fix`, `test`, `docs` route small work.
- Blocked states route correctly: unresolved critical review findings route to fix, red tests route to test, never straight to ship.
- Phase-stop contract: never chain spec to ship in one call; invoking `next` counts as approval for that phase gate only, never past a critical finding.
- Idle: choose the highest-priority non-shipped row; honours the wave order in the queue epic.

---

## 3. Acceptance Criteria

- **AC-1**: `agtoosa next` on a repo with three stories in different phases picks the right one and prints the banner.
- **AC-2**: `next dry` changes nothing on disk (asserted by test).
- **AC-3**: A blocked review never routes to ship.
- **AC-4**: Works from the Master-Plan alone with no network and no tracker.
- **AC-5**: Documented in the skill so Claude, Cursor and Codex call the same router.

---

## 4. Dependencies

#55 hooks (phase guard), #56 on-demand skills. Feeds DEV-226 to DEV-230.

## 5. Delivered

Docs: docs/simple-flow.md. Tests: tests/test_next_router.py.

Approval divergence (DEV-268): the legacy `/agtoosa-next` sequential approval contract is replaced by the signed approval record written by `agtoosa spec approve` (approver defaults to git user.name or the OS user); deploy and maintenance stay human-only.
