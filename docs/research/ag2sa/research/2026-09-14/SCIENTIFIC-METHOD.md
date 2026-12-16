# Scientific and mathematical value for the successor

This is a proposed capability and evaluation design, dated 2026-09-14. It does not report measured productivity improvements. It follows from the four [repository reviews](README.md) and supplements the [product recommendation](RECOMMENDATION.md).

**Make scientific claims reproducible**

The first useful science feature is an experiment record linked to a requirement. Each record should include:

- Question, hypothesis, assumptions and a prespecified acceptance/failure condition.
- Input fixture or dataset/version/hash, provenance, schema, units and missing-data policy.
- Exact source commit plus dirty-tree digest if applicable; dependency lock, OS/architecture, hardware and relevant service versions.
- Method, configuration, random seeds, repetitions, warmup and order/randomization strategy.
- Baseline, candidate result, raw measurements, correctness checks, failures, exclusions and uncertainty.
- Runner identity, times, command/arguments, resource/network policy and output hashes.
- A human-readable conclusion that distinguishes observations from interpretation and unresolved limitations.

For example: “The cache reduces p95 latency by at least the declared target on this workload without changing outputs.” The runner verifies output equivalence, measures both versions on matched conditions, retains raw samples and reports the interval for the difference. If output correctness fails, the candidate does not become a performance improvement merely because it failed quickly. This directly addresses the [Agtoosa2 failing-call benchmark probe](evidence/agtoosa2-probes.json).

Use explicit benchmark adapters and fixtures. Do not discover an arbitrary application function, import it and repeatedly invoke it without knowing its arguments or side effects. Timeouts, resource ceilings and separation from the main product process belong to the runner contract. Failed, unsupported, canceled and infrastructure-error runs remain distinguishable from measured success.

**Useful mathematical tools**

| Tool | Engineering question | Assumptions and limits |
|---|---|---|
| Directed reachability and strongly connected components | What may be affected? Where are dependency cycles? | Meaning depends on edge direction/type and graph coverage; reachability is potential impact, not certain runtime effect |
| Critical-path analysis | Which dependencies impose the earliest possible finish? | Assumes a DAG, meaningful duration estimates and ignores resource contention unless explicitly modeled |
| Resource-aware scheduling | Which tasks can proceed with available agents/reviewers and write access? | Estimates, context costs, shared files and human gates must be represented; shortest nominal task is not always best |
| Budgeted retrieval | Which evidence is useful within a context budget? | Relevance is estimated; must retain provenance/uncertainty and test actual task outcomes |
| Set cover / weighted coverage | Which checks cover the declared impacted requirements within time limits? | Coverage mapping may be incomplete; a selected subset does not establish absence of regression |
| Property-based and metamorphic tests | Which invariants should hold across many inputs or transformations? | Passing sampled checks does not prove a universal theorem; generated domains must represent real inputs |
| Statistical experiment comparison | Is a change's measured effect useful and reproducible? | Matched workloads, correctness, repetitions and uncertainty are required; avoid tuning on the held-out evaluation |
| Formal state-machine modeling | Can a modeled workflow reach an invalid state or deadlock? | Results apply to the model and stated assumptions; implementation conformance needs its own evidence |

These tools should emit findings the developer can inspect, not an opaque “project health 97.4” score.

**Dependency scheduling**

Let a task graph be a DAG with tasks `V`, prerequisite edges `E`, and estimated duration `d(v)`. The earliest finish ignoring constrained resources is:

```text
EF(v) = d(v) + max(EF(u) for u in prerequisites(v))
max(empty set) = 0
critical_path_duration = max(EF(v) for v in V)
```

This is an optimistic lower bound on makespan when agents, test machines, reviewers or file ownership are constrained. It is useful for explaining blockers and identifying a bottleneck. It is not a delivery date by itself. Task cycles must be resolved or modeled as explicit iterative processes before applying this calculation.

Once there is enough observed history, forecast ranges using duration distributions and simulations, including correlated delays and human review. With insufficient history, show assumptions and broad ranges. Do not claim calibrated probabilities from a few LLM-generated duration guesses. Record estimated versus actual effort so the model can be evaluated.

**Impact analysis and context selection**

Compute impact on a typed subgraph. A `calls` edge and a `mentions` edge should not contribute identically to change risk. Report observed runtime and possible static dependencies separately. Unknown resolution widens uncertainty; missing edges cannot justify a safe-delete verdict. A source hash that is fresh says the input matches the snapshot, not that extraction was complete or semantically correct.

For a context budget `B`, treat candidate chunks with token cost `c_i` and estimated incremental utility `u_i` as a selection problem:

```text
maximize estimated utility of selected chunks
subject to sum(c_i) <= B
and required task constraints / citations / caveats are retained
```

A greedy method can be a practical heuristic, but duplicates, complementary chunks and long-range dependencies mean utilities are not generally independent. Do not describe a ranking heuristic as globally optimal. Compare lexical-only, lexical+graph, and optional semantic retrieval on held-out tasks; measure answer/edit correctness and citation support as well as tokens. If mandatory context exceeds the budget, return an explicit overflow or request a larger budget rather than silently dropping constraints.

**Acceptance coverage**

For the explicitly required subset `A_required` of declared criteria, a simple policy-oriented measurement is:

```text
verified_coverage =
  sum(weight(a) for a in A_required with applicable, fresh, passing evidence)
  / sum(weight(a) for a in A_required)
```

Use positive weights. Optional criteria cannot increase this required-coverage score. Weights express a team's priorities, not objective truth. Zero criteria yields unavailable, not 100%. Keep excluded/non-executable criteria explicit and give them another verification method. Passing tests establish their tested assertions; they do not automatically establish the entire natural-language criterion. Maintain reviewed mappings and surface mismatches.

A release rule should separately check required criteria, check freshness, source identity, configured approvals, unresolved blockers and allowed exceptions. It should never be possible to manufacture a ship-ready result simply by adding a criterion node or checking a task box. A hash verifies content identity; it does not prove that the criterion was satisfied.

**Properties and formal models**

Useful starter properties for this product include:

- Incremental and clean indexes agree after a generated sequence of edits/deletions/renames.
- Rebuilding derived state leaves authored work and recorded evidence unchanged.
- Two tasks or features cannot collide because their display names or local sequence numbers match.
- Retrying a job does not duplicate evidence or apply a patch twice.
- An approval of revision A does not approve a changed revision B.
- No completed measurement silently contains failed invocations.
- Canceled upgrades preserve user edits and have a defined recoverable state.

Hypothesis supports generated input testing and stateful testing; use it or an equivalent language tool to search for counterexamples and retain minimized reproductions. This is an integration proposal, not a claim that generated tests prove all behaviors. [Hypothesis documentation](https://hypothesis.readthedocs.io/en/latest/), [stateful testing](https://hypothesis.readthedocs.io/en/latest/stateful.html).

Model only the highest-consequence protocols initially: concurrent publication, task ownership and approval transitions. TLA+/TLC provides tools for checking modeled safety/liveness; formal modeling should stay optional for ordinary feature work. Retain the model, checker version, configuration and result as evidence, and document which implementation behavior the model covers. [TLA+ tools](https://lamport.azurewebsites.net/tla/tools.html).

**Evaluate the product rather than the marketing**

Use the same model/version, repository revisions, tasks, time/tool limits and approval policy when comparing:

1. Agent with ordinary search/read tools.
2. Agent with Spec Kit workflow.
3. Agent with graph-assisted retrieval.
4. Agent with the proposed combined core.

Include graph and workflow ablations so a gain can be attributed to the component that produced it. Use fresh sessions/workspaces, randomized or counterbalanced order, independent reviewers, and held-out repositories/tasks. Separate development fixtures from evaluation data; retain all failures and timeouts. Include small repositories, multi-package projects, unsupported-language cases, ambiguous symbols and incomplete requirements.

Track task success, regressions, human review minutes, elapsed time, tool calls, input/output tokens, billed cost if available, and infrastructure failures. A useful economic measure is total evaluated cost divided by successfully completed tasks, with failures included in total cost. Report coverage of the cost accounting and the zero-success case explicitly. Fewer tokens alone can mean missing relevant evidence.

SWE-bench's evaluation design applies patches to real repositories and executes their tests in a controlled environment; it is a useful reference for reproducible task evaluation, while a product-specific suite must add onboarding, requirement quality, human review and project-management outcomes. [SWE-bench evaluation guide](https://www.swebench.com/SWE-bench/guides/evaluation/).

Prespecify primary outcomes and minimum practically useful effects. Report paired differences, uncertainty and sample sizes. When resampling, treat tasks/repositories as units rather than counting repeated tool calls as independent evidence. Use a usability pilot to find defects and size a later study; no fixed tiny sample warrants a universal superiority claim. Avoid cherry-picking one language, successful queries, favorable seeds or the most expensive baseline.

**Engineering accuracy evaluation**

For source extraction, independently label symbols, directed typed relationships, source spans, aliases and cases where abstention is correct. Report precision `TP/(TP+FP)` and recall `TP/(TP+FN)` by language and relationship type, along with raw denominators, excluded cases and uncertainty. Handle zero denominators as undefined rather than favorable scores. Measure false concrete resolutions on ambiguous examples separately.

Test actual user paths: build→modify→query, install→upgrade→invoke, and task→check→readiness. A directly passing storage helper test cannot establish that the CLI calls the helper; the [Agtoosa2 review](reviews/agtoosa2.md) demonstrates this distinction. Test crashes around commit boundaries and missed watch events. SQLite supplies transactions, but software must use those boundaries correctly. [SQLite transactions](https://www.sqlite.org/lang_transaction.html).

Before claiming scientific benefit, the successor must reject false evidence, reproduce its own results, explain uncertainty, and improve at least one important outcome under a credible comparison. That standard should govern its release claims as well as the projects it helps developers build.
