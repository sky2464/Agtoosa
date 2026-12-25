---
name: agi-plan
description: "Internal track (Agtoosa repo only): plan an engine change with a measurable claim first."
---

<!-- agtoosa-managed-skill -->
# Plan an engine change

0. Run `agtoosa track --request engine`. If it says the track is not engine or this is not the Agtoosa repository, say these skills are for developing Agtoosa itself and stop.
1. State the claim as a number or a failing case (for example a gold-label recall) before any code.
2. Run the interview below, then `agtoosa spec new "<title>"` naming the engine modules touched; criteria must be checkable by a test or by `scripts/evaluate_graph_quality.py`.
3. Run `agtoosa spec analyze <DEV-id>` until there are no must-fix gaps, then run `agtoosa spec approve <DEV-id>` to mark it ready to build; `agtoosa spec verify <DEV-id>` confirms a signed approval where the policy requires one.

## The interview

Run it before anything is written: no spec, plan row or task until it ends. A detailed request is input; it does not replace the interview of a full spec.

1. **Research first.** Read the code, the plan and the specs. State what you are at least 80% sure of as a finding, and do not ask about it.
2. **Ask one question at a time**, then end your turn and wait for the answer. Offer 2 or 3 options taken from what you found, mark one as recommended, and always accept the person's own words.
3. **Build each question on the last answer.** Say what in that answer led to this question. Never work through a fixed list of questions. An answer in the person's own words can open new questions; follow them.
4. **Stop** when these are known or found: goal and proof, smallest useful scope, what is out of scope, who is affected, what could fail, security, how it is tested, how it is rolled out.

| Request | Questions |
|---|---|
| Full spec | at least 2, normally up to 8; then offer to continue or to go ahead with written assumptions |
| Small task | 0 to 3; ask only what is unclear |
| Setup, existing project | up to 12 |
| Setup, empty project | 2 |

If the person says to go ahead with your assumptions, stop asking and write down each assumption.

**Then rewrite the request as a work order, even when it was clear.** Whoever builds it sees only the task's line and the criteria it names, so each task says: **Do**, **Change only** (files in backticks), **Leave alone**, **Test**, **Done when** (a command), and its criteria (AC-n).

- Small task: show the work order and add it in the same turn.
- Full spec: record the interview in the spec's `## Interview` section: what you found without asking, each question as `- **Q1**: question — **Answer:** answer`, and the assumptions. If the person accepted assumptions instead of answering, put their words after `- **Assumptions accepted by the person:**`. Show the spec, mark it ready, and do not wait for a reply.
