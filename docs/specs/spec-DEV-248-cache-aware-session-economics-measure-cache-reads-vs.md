# DEV-248: Cache-aware session economics — measure cache reads vs writes and avoid chatter turns

> **Cycle:** DEV-248  
> **Wave:** 3 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#112](https://github.com/sky2464/Agtoosa/issues/112) — Epic #85 — cost-aware, resilient operations  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

AtoBots measured that the bill is cache writes (new sessions, expired caches, huge resumed contexts), not reads, and that even a one-word reply is a full turn. Design for the cache, not just for fewer tokens.

**Source:** AtoBots cost-control design (thinker/worker tiers, over 90% cache reads by construction).

**Already in AgToosa (not to be duplicated):** #38 shrinks the context, #39 routes models, #40 reports cost. None reports cache behaviour or acts on it.

---

## 2. Scope

- Read local session transcripts and report cache read/write ratio, turns per task and context size per session.
- Warn before resuming a session with a large expired context; suggest a fresh session with a compiled pack.
- Guidance and hooks that batch instructions and avoid acknowledgement-only turns; rotation by idle time and size.

---

## 3. Acceptance Criteria

- **AC-1**: Report shows ratio and top costly turns for a fixture transcript.
- **AC-2**: Resume warning appears above a configurable size and idle time.
- **AC-3**: No network or telemetry; local files only.

---

## 4. Dependencies

#38, #39, #40.

---

## 5. Delivered

Docs: docs/operations.md. Tests: tests/test_ops.py.
