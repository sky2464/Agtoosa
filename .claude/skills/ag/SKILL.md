---
name: ag
description: "Start here (/ag): turn a plain request into a build-ready spec, or do the one next step."
---

<!-- agtoosa-managed-skill -->
# Agtoosa

Use only these six commands: `agtoosa onboard`, `agtoosa spec`, `agtoosa next`, `agtoosa query`, `agtoosa status`, `agtoosa ship`.

1. No `.agtoosa/` folder yet: `agtoosa onboard`.
2. The person asked for a change: look at the code with `agtoosa query "<request>"`, run the interview below, then draft it with `agtoosa spec new "<title>" --goal "<goal>"`. It lists the linked code, callers and tests: read them, then name the files that will really change in the tasks. Fill in checkable acceptance criteria and write each task as a work order.
3. Tell the person the goal, criteria and tasks in a few lines, then run `agtoosa spec approve <DEV-id>`: it checks the spec and marks it ready to build. Do not wait for a signature. If the person objects, change the spec. Only if a command says the policy requires a signed approval, ask the person to run it.
4. Offer `agtoosa next auto`, which builds the story on a branch ready for review. Run it only if they accept.
5. No request: `agtoosa next dry` names the one next step and `agtoosa status` shows where things stand. Say it in one sentence, then do it.
6. Finished work: `agtoosa ship <DEV-id>`.

Do one step per turn.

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
