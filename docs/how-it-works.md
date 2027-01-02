# How the graph, the scan and the spec work together

Agtoosa joins three things: a map of your project (the graph), a plan for each piece of work (the spec), and the checks that prove the work is done. Everything runs on your machine.

<img alt="Five steps: scan, spec, context, build, prove, all linked by one project graph" src="assets/how-it-works.png" width="100%">

## The five steps

| Step | What happens | You run | Recorded in |
|---|---|---|---|
| 1. Scan | Agtoosa reads code, tests, specs, decisions and plan files and links them into one graph. | `agtoosa graph build` (done for you by `agtoosa onboard`) | `.agtoosa/graph.db` |
| 2. Spec | A request becomes a spec with acceptance criteria (`AC-1`, `AC-2`) and small tasks. Quality checks flag vague or missing criteria, then `spec approve` marks it ready to build. | `/ag-plan`, or `agtoosa spec new`, `spec analyze`, `spec approve DEV-n` | `docs/specs/spec-DEV-n-*.md`, an approval record |
| 3. Context | For a task, the graph picks the criteria, tasks, code and decisions that matter and fits them in a token budget. Each line cites its source and says if the file changed since indexing. | `agtoosa query "<target>" --budget 1500` (or your AI asks over MCP) | Not stored; built from the graph each time |
| 4. Build | The AI builds one task. One command, `agtoosa build DEV-n --done --test "<command>"`, then refreshes the graph, runs the strict architecture review and the test, ticks the task and commits its files. It stops at the first failure. `agtoosa build DEV-n --dispatch` can run agents on isolated branches instead. | `/ag-build` | Task ticks in the spec, `.agtoosa/runs.jsonl` |
| 5. Prove | A criterion counts as proven when a test cites it (`# DEV-n AC-2`). Strict review blocks code that no approved spec owns and criteria that lost their proof. Ship checks tasks and evidence, then releases. | `agtoosa review --strict`, `/ag-ship` | `.agtoosa/evidence/`, changelog, retro |

## A small example

You ask for discount codes in a small shop app.

1. **Scan.** Agtoosa indexes `cart.py`, `checkout.py` and `tests/test_cart.py`.
2. **Spec.** Your AI drafts `DEV-001: Discount codes`. Criterion `AC-1` says the cart applies a valid code, and the task names `cart.py` as the file to change. `agtoosa spec new` lists the code the graph links to the request, so your AI knows where to look. It tells you the plan, and you can change it at any point.

   ```text
   Linked code (suggested):
   - cart.py: cart_total, price
     - Called by: checkout in checkout.py
     - Tests: test_total in tests/test_cart.py
   ```

3. **Context.** `agtoosa graph impact cart_total` shows that `checkout()` calls the function and `test_total()` tests it, so your AI knows what the change can break.
4. **Build.** Your AI edits `cart.py` and adds a test marked `# DEV-001 AC-1`.
5. **Prove.** The strict review passes. If the AI also changes `checkout.py`, which the spec never named, the review stops it:

```text
Architecture Review Verdict: 🚫 [BLOCKED]
   - DEV-001 Discount codes: AC-1=proven
   - Code change has no owning spec: 'checkout.py' is not listed in any approved spec task.
```

## What the graph holds

Code files and symbols, specs with their criteria and tasks, tests, decisions (ADRs), plan items, pull requests, agent runs and evidence. Links join them: a story has criteria, a criterion is proven by a test, a test covers code, a decision explains a choice. So one question gets one cited answer:

```bash
agtoosa query project "which code, tests and decisions support DEV-278?"
```

See [project-graph.md](project-graph.md).

## Scanning

Scanning is local code analysis: files are parsed, not run, and no AI model reads your code to build the map. Two ways to scan:

- **Your own project:** `agtoosa graph build` indexes it. Unchanged files are skipped, so re-indexing is fast.
- **A repository you do not own:** `agtoosa scan <folder or URL>` never writes into it. It produces a cited report (languages, entrypoints, dependency cycles, hotspots, dead-code candidates, test gaps) and a suggested spec backlog. Each suggestion is a starting point for step 2. See [threat-model-scanning.md](threat-model-scanning.md).

## Where the AI comes in

Your AI assistant is the one that writes the spec text and the code. Agtoosa does not replace it. It gives it three things: the map (step 3, over the MCP server or `agtoosa query`), the rules (the approved spec and the architecture gate), and a way to prove the result (step 5). A project can also require a signed approval on every spec ([policy.md](policy.md)). `/ag-ship` merges a finished story into `main` once CI is green, because running it is the go-ahead. It runs only the related tests on your machine, leaves the full suite to CI, pushes once and ends; GitHub merges when the checks pass. If one fails, the fix goes on the same branch and still belongs to the story. Publishing a version and deploying stay with a person.

## Keeping it honest

- **Drift gate.** Once a project has specs, `agtoosa review --strict` blocks a change to a code unit that no approved spec owns. See [spec-drift.md](spec-drift.md).
- **Spec quality.** `spec clarify`, `spec checklist` and `spec analyze` catch vague or missing criteria before approval. See [spec-gates.md](spec-gates.md).
- **Plan stays true.** `agtoosa plan reconcile` updates story status from git, pull request and CI events. See [project-manager.md](project-manager.md).
- **Agents on rails.** `agtoosa build DEV-n --dispatch` hands each work package to an agent on its own branch, with a time and token budget. See [agent-runs.md](agent-runs.md).
