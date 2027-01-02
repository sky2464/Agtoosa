---
description: "Start here: turn a plain request into a build-ready spec. With no request, or as `/ag next`, do the one next step in the plan."
---

<!-- agtoosa-managed-command -->
# Agtoosa

Handle tool maintenance first, before onboarding or planning. For `/ag update`, `/ag upgrade`, `/ag update agtoosa` or “update agtoosa”, run the `agtoosa` executable with the matching `update` or `upgrade` subcommand. For `/ag update --check` or “check for Agtoosa updates”, use `update --check` (read-only). Forward explicit supported flags unchanged as separate arguments; never add --yes, --accept-breaking or --allow-unverified. Report the result and stop. Requests like “update the cart” remain product work.

For product work use only these six commands: `agtoosa onboard`, `agtoosa spec`, `agtoosa next`, `agtoosa query`, `agtoosa status`, `agtoosa ship`.

Before planning, route `/ag ship` directly to `/ag-ship` and stop here. Accept only the exact command, optionally followed by a DEV-id or `all` and an optional `--wait`, or by `--finish vX.Y.Z`. Preserve those arguments. Other phrases like `/ag ship a new button` remain product requests.

First read the words typed after `/ag` in the same message. No words, or only the word `next`: do the next step. Anything else is a request, even when it starts with "next" (`/ag next to the cart, add a button`).

No `.agtoosa/` folder yet: run `agtoosa onboard` before either one.

Otherwise run `agtoosa ship follow-up` once. If it reports a failed or unfinished item, mention it in one line with its next step, then go on with the request. If all is finished or unknown, say nothing and never wait for it.

## The next step: `/ag` or `/ag next`

1. `agtoosa next dry` names the one next step, why, the code and tests the project graph links to it, and the slash command that takes it.
2. `agtoosa status plan` reviews `docs/Master-Plan.md` read-only and `agtoosa status git` summarises story activity. Mention a finding only if it changes the next step.
3. Say the step in one sentence, then follow the slash command it names: `/ag-plan` when the story needs a spec, `/ag-build` when tasks are open or a review is due, `/ag-ship` when all tasks are done or a finished story is still in the queue.
4. Nothing open: say so, then offer the code it suggests from the graph, or one plan finding to fix, as the next request. Let the person pick.

## A request: `/ag <what you want>`

0. `agtoosa next step "/ag <what you want>" --json` says what may happen now. For `edit`: make the change yourself, run the checks, report the real result with `--edited --verification passed|failed`, and finish at `done`; no spec is written. For `answer`, `ask` or `authorize`: reply and stop. For `interview`, `plan` or anything that needs a spec: continue below.
1. Look at the code with `agtoosa query "<request>"`, run the interview below, then draft it with `agtoosa spec new "<title>" --goal "<goal>"`. It lists the linked code, callers and tests: read them, then name the files that will really change in the tasks. Fill in checkable acceptance criteria and write each task as a work order.
2. Tell the person the goal, criteria and tasks in a few lines, then run `agtoosa spec approve <DEV-id>`: it checks the spec and marks it ready to build. Do not wait for a signature. If the person objects, change the spec. Only if a command says the policy requires a signed approval, ask the person to run it.
3. Offer `agtoosa next auto`, which builds the story on a branch ready for review. Run it only if they accept.

Do one step per turn.

## How to talk

Keep Agtoosa's own steps quiet: no command names, story administration or internal terms unless asked. For a routine edit say what changed and what was checked, in at most three short lines. Say skipped, reused, failed or pending as such; never call them passed. Show a blocker and the one decision you need right away. A queued release is not delivered. Give reasons and commands when the person asks, or before acting in `guided` mode.

## The interview

Run it before anything is written: no spec, plan row or task until it ends. A detailed request is input; it does not replace the interview of a full spec.

1. **Research first.** Read the code, the plan and the specs. State what you are at least 80% sure of as a finding, and do not ask about it.
2. **Ask one question at a time**, one short decision, then end your turn and wait for the answer. Offer 2 or 3 options taken from what you found when they help, mark one as recommended, and always accept the person's own words.
3. **Build each question on the last answer** and on everything already known. Say what in that answer led to this question. Never work through a fixed list of questions. An answer in the person's own words can open new questions; follow them.
4. **Pick the decision that would change the work most.** Drop questions an answer has settled on the way. There is no minimum or maximum number of questions.
5. **Stop** when scope, what is out of scope, constraints, success proof and material risks are settled, and another answer would change neither the work nor its proof. One answer can be enough. A clear request still gets one focused scope check unless that is already confirmed.
6. **No progress:** if a needed decision stays open after a reply, say what is blocked once and pause. Do not repeat the question, guess, or write the plan. Silence is never a yes.

If the person says to go ahead with your assumptions, stop asking and write down each assumption.

Before drafting, state the outcome, proof, smallest scope, exclusions, constraints and open trade-offs. A later conflicting answer reopens only that decision; changed approved scope needs `agtoosa spec amend` and approval again.

**Then rewrite the request as a work order, even when it was clear.** Whoever builds it sees only the task's line and the criteria it names, so each task says: **Do**, **Change only** (files in backticks), **Leave alone**, **Test**, **Done when** (a command), and its criteria (AC-n).

- Small task: ask only if something is unclear, show the work order and add it in the same turn.
- Full spec: record the interview in the spec's `## Interview` section: what you found without asking, each question as `- **Q1**: question — **Answer:** answer`, the `- **Scope**:`, `- **Excluded**:`, `- **Constraints**:`, `- **Proof**:` and `- **Risks**:` decisions, and `- **Open**:` for anything still undecided. If the person accepted assumptions instead of answering, put their words after `- **Assumptions accepted by the person:**`. Show the spec, mark it ready, and do not wait for a reply.

Words typed after the command: $ARGUMENTS
