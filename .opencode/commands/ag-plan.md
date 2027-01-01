---
description: "Turn a request into a build-ready spec with acceptance criteria and tasks. Sets the project up on first use."
---

<!-- agtoosa-managed-command -->
# Plan the work

0. `agtoosa track --request "<request>"` first: follow the plan rules it prints.
1. Run the interview below. It comes before every command that writes: `agtoosa init`, `agtoosa task add` and `agtoosa spec new`.
2. First use only (skip if `.agtoosa/` exists): `agtoosa init --no-input --name <name> --goal "<one sentence>"`, with the other answers in `--users`, `--proof`, `--workflow` and `--epic`. Ask which version comes first and which test stages (alpha, beta, rc) precede a final release, and pass `--first-version <version>` and `--stages <list or none>`. In a project that is already set up, `agtoosa release` says whether that choice is still missing; ask before the first spec and save it with `agtoosa release rule --first <version> --stages <list>`. Small bug or chore with no spec needed: `agtoosa task add "<work order in one line>"`, then stop.
3. `agtoosa graph build`, so the spec starts from the code as it is now.
4. `agtoosa spec new "<title>" --goal "<goal>" --change feature` (or `fix`, `breaking`). The spec, with all its tasks, joins the planned version that fits that size. Work for different versions goes in separate specs. For a suggestion from a scan: `agtoosa spec new --from-scan <scan id> --item SCAN-n`. Record the interview in its `## Interview` section; a full spec cannot be marked ready without it.
5. Read the linked code, callers and tests it lists; they are suggestions. `agtoosa graph impact <symbol>` shows what else a change would reach. Fill in acceptance criteria that can be checked, and tasks written as work orders, small enough for one sitting, that name, in backticks, the files that will change. Those names link the story to its code in the graph.
6. Two or more parts that can be built separately: add a `## Work Packages` table, `| id | title | tasks | depends_on | owned_files | verification | role | tier |`. Ids are `WP-1`, `WP-2`; owned files (tests too) and commands go in backticks; no two unordered packages own the same file. `agtoosa plan check-parallel <DEV-id>` shows the waves. One part: no table.
7. Run `agtoosa spec clarify <DEV-id>`, `agtoosa spec checklist <DEV-id>` and `agtoosa spec analyze <DEV-id>` until there are no must-fix gaps.
8. Tell the person the goal, criteria, tasks and target version in a few lines (`agtoosa release plan <version> <DEV-id>` moves the story), then run `agtoosa spec approve <DEV-id>`: it checks the spec again and marks it ready to build. Do not wait for a signature. Only if a command says the policy requires a signed approval, ask the person to run it; `agtoosa spec verify <DEV-id>` confirms that one.

Do not start building before the spec is marked Build-ready.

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
