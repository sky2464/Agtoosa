# Epic EPIC-006: Safe, visible agent runs

**Status:** Delivered (2026-12-23). All stories are shipped.
**Parent roadmap:** [Master Plan](../Master-Plan.md), Wave 9.
**Predecessor:** [EPIC-004](epic-004-end-state-knowledge-os.md) (DEV-281 agent run orchestration).
**Children:** DEV-294 to DEV-297.

## 1. Goal

A person can leave agent runs going and trust what they find afterwards: a crash cleans itself up, a usage limit does not end the work, only the person's own Studio page can change things, and one screen shows what happened.

## 2. Child specifications

| Order | Story | Title | Depends on |
|---|---|---|---|
| 1 | DEV-294 | [Recover an interrupted dispatch](spec-DEV-294-recover-interrupted-dispatch.md) | DEV-281 |
| 1 | DEV-295 | [Require a session token for Studio writes](spec-DEV-295-studio-session-token.md) | DEV-292 |
| 2 | DEV-296 | [Handoff notes and agent fallback](spec-DEV-296-handoff-notes-and-agent-fallback.md) | DEV-281, DEV-284 |
| 3 | DEV-297 | [Studio view of agent runs](spec-DEV-297-studio-runs-view.md) | DEV-295, DEV-296 |

## 3. Epic acceptance

- **AC-01**: A killed dispatch is recovered by the next one without hand-deleting files (DEV-294).
- **AC-02**: No Studio write succeeds without the launch token (DEV-295).
- **AC-03**: A usage-limited run carries on with the next listed agent, and every stopped run leaves a note (DEV-296).
- **AC-04**: Run state, evidence and waiting decisions are visible in Studio, read-only (DEV-297).

## 4. Non-goals

- No approve, merge or dispatch buttons in Studio.
- No hosted service and no new runtime dependency.
