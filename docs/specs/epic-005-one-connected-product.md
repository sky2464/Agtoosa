# Epic EPIC-005: One Connected Product

**Status:** Planned (2026-12-23); specs await owner approval.
**Milestone:** 23 — one simple product over the engines built so far.
**Parent roadmap:** [Master Plan](../Master-Plan.md), Wave 8.
**Predecessor:** [EPIC-004](epic-004-end-state-knowledge-os.md), delivered.
**Children:** DEV-287 to DEV-291.

## 1. Goal

Agtoosa becomes one product with four parts that feed each other: a code graph that maintains itself, specs that drive agents, a project plan that updates from real work, and an optimizer that gives each agent the right context. A person sees six commands and one next step. The mathematics decides what to show and stays out of sight unless asked for.

## 2. What the review found (2026-12-23)

The engines exist. They are not connected, and the surface shows all of them at once.

| Pillar | Built | Gap | Story |
|---|---|---|---|
| Graph knowledge | Incremental index, impact, cited project graph | Read commands do not refresh the graph, so an answer can be stale | DEV-287 |
| Project management | Schedule, capacity, reconcile, digest | `docs/plan/plan.json` is missing here, there is no forecast, and `next` ignores the schedule | DEV-288 |
| Spec-driven agents | Signed approvals, drift gate, dispatcher | Dispatch needs a hand-written file and has not been run with a real coding agent | DEV-289 |
| Coding optimizer | Budgeted selection with a certificate per pack | Packs held 44 percent of changed files at 1,500 tokens and 57 percent at 6,000 on 40 held-out commits; nothing is learned from real runs | DEV-289 |
| Simple surface | `onboard`, `/ag` skills, Studio | 95 top-level commands and 32 MCP tools; no spec, plan or agent screen in Studio | DEV-290, DEV-291 |

The optimizer figures come from `docs/evidence/dev-286-replay-result.json`.

## 3. Owner decisions (2026-12-23)

1. All three front doors are first class: the CLI, AI chat through `/ag`, and Studio.
2. After a person approves a spec, agents run through to a branch that is ready for review. The person approves the merge.
3. Advanced commands are hidden, not retired. Most people should need only a few commands; power users keep all of them.

## 4. The loop

```mermaid
flowchart LR
    S["Person approves a spec"] --> N["One work order"]
    G["Code graph"] --> N
    P["Project plan"] --> N
    N --> A["Agent in its own worktree"]
    A --> E["Tests and architecture gate"]
    E --> G
    E --> P
    E --> M["Measured results"]
    M --> N
    E --> B["Branch ready for review"]
    B --> R["Person approves the merge"]
```

One shared snapshot (`agtoosa/workflow/project_state.py`) holds the next step, graph health, plan, runs and waiting decisions. CLI, MCP and Studio only render it, and a parity test keeps them in agreement.

## 5. The mathematics, and what each part may claim

| Question | Method | Permitted claim |
|---|---|---|
| Which code matters? | PageRank combined with query match (built) | A ranking, not proof of relevance |
| What fits the budget? | Greedy selection of a submodular score with an upper bound (built) | The certified ratio for that pack only |
| Which agents can run together? | Conflict graph over owned files and direct dependents | No known overlap; an unresolved link forces one at a time |
| What comes next? | Longest remaining dependent chain inside the owner's wave | An ordering rule with a printed reason |
| When will it finish? | Seeded simulation over past actual-to-estimate ratios | 50 and 80 percent dates with sample size, or insufficient history |
| Is the budget right? | Hit share and tokens from real runs | A proposal after at least 10 tasks; a person accepts it |

Rule for the whole epic: a number shown to a person is either measured, with its sample size, or proven for that exact result. Otherwise it is labelled unknown. Method names appear only with `--explain`.

## 6. Order

1. Land `fix/critical-review-findings` first. It closes cross-site writes to Studio and adds the shared freshness check. It conflicts with `main` in `agtoosa/core/findings.py`, `agtoosa/federation/manager.py` and `agtoosa/graph/server.py`.
2. DEV-287 and DEV-288 are independent of each other.
3. DEV-289 joins them.
4. DEV-290, whose help and MCP tasks can start at any time.
5. DEV-291.

Each story is one pull request.

## 7. Out of scope

- Removing or renaming commands.
- A hosted service, accounts or telemetry.
- Automatic push, merge, release or deploy.
- Claims against other tools without measured evidence.
- New graph theory. The existing methods are connected first.

## 8. Epic acceptance

- **AC-01**: On an empty repository, `agtoosa onboard` followed by `agtoosa next` prints a runnable first step (DEV-290).
- **AC-02**: A story goes from approved to a review-ready branch with `next auto` and no manual build or plan sync (DEV-287, DEV-288, DEV-289).
- **AC-03**: The CLI, MCP and Studio report the same next step for the same project (DEV-291).
- **AC-04**: All 95 command names recorded on 2026-12-23 still parse (DEV-290).
- **AC-05**: Pack hit share from real runs is reported with its sample size beside the replay baseline (DEV-289).

## 9. Known limits

- A process that runs as the same OS user can read the approval key. The Studio session link does not change that; see `docs/threat-model-approvals.md`.
- Dispatch guards detect and refuse. They are not an OS sandbox.
