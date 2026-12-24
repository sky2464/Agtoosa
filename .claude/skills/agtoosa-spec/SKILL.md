---
name: agtoosa-spec
description: "Read a story's acceptance criteria and tasks, then verify it can ship."
---

<!-- agtoosa-managed-skill -->
# Work from a spec

1. Read the story: `agtoosa spec <DEV-id>` shows criteria, tasks and status.
2. Build against the criteria. Tick each `- [x] **Task n.m**` in `docs/specs/spec-<id>-*.md` as it lands.
3. Gate: `agtoosa ship <DEV-id>`. Add `--require-evidence` to also demand a linked test.
4. `agtoosa ship all` checks every story.

A story with no tasks and no recorded done status cannot ship. Do not edit a spec to pass the gate.
