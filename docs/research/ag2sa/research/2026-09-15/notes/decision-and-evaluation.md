# Decision-making and evaluation for Ag2sa

Research date: 2026-09-15. Proposal, not implemented behavior or a novelty claim. This challenges [RECOMMENDATION.md](../../2026-09-14/RECOMMENDATION.md) and [SCIENTIFIC-METHOD.md](../../2026-09-14/SCIENTIFIC-METHOD.md). Five primary sources are linked below; formulas and worked examples are proposed applications, not reported Ag2sa results.

## Replace a collection of algorithms with one decision loop

The strongest differentiator is: **show which missing observation could change the next engineering decision, obtain it within the available resources, then reconsider the decision.** A check can be a test, compiler query, source inspection, experiment, or a consequential question to the user. More graph edges, context tokens, passing tests, or entropy reduction are not independently valuable.

Howard's information-value theory explicitly joins uncertainty with consequences: information has value through its effect on a decision, and information values need not be additive. This supports decision-focused checking; it does not supply probabilities, utility values, or a ready-made software policy. Access here covered the publisher-indexed abstract, not the full article. [Howard, *Information Value Theory*, 1966](https://ieeexplore.ieee.org/document/4082064/).

The loop is:

1. Identify one decision, its alternatives, policy constraints, and current source revision.
2. Identify claims on which the alternatives depend; retain supporting and contradicting evidence separately.
3. Eliminate policy-inadmissible actions; propose checks that could resolve remaining consequential uncertainty.
4. Select and schedule an affordable check or independent ready task; explain why.
5. Record the result, including failure or ambiguity, and re-evaluate. Stop, abstain, or escalate when the budget or evidence is insufficient.

This is a small policy module consuming Work/Evidence/Knowledge records, not another agent orchestrator. The runner owns execution; policy owns admissibility; an optional optimizer proposes plans. Optimizer failure must leave a valid deterministic fallback.

## Make uncertainty operational

For each narrowly scoped claim, track two flags: applicable support exists; applicable contradiction exists. Their combinations mean **unknown, supported, refuted, conflicting**. These describe evidence, not ultimate truth. “Supported” is not synonymous with release-ready. Staleness and unsupported methods are separate applicability attributes: a stale result remains visible but cannot silently serve as current evidence.

A failed runner is not automatically a failed product assertion. Contradictory runs require checking revision, environment, fixture, and nondeterminism; do not average their labels or let the newest overwrite the other. If assumptions yield no consistent scenario, report that inconsistency rather than calculating a vacuous safety result. Do not manufacture independence from repeated calls to the same model or verifier.

Keep abstention useful: return the unresolved claim, consequence, and proposed resolving check. Evaluate both the fraction of decisions attempted and error among attempted decisions. Selective-classification research formalizes this risk–coverage tradeoff, but its guarantees rely on assumptions including i.i.d. labeled samples. Its image-classification bounds cannot be transferred to evolving repositories or correlated agent runs. [Geifman and El-Yaniv, 2017, §§2–3](https://papers.nips.cc/paper_files/paper/2017/file/4a8423d5e91fda00bb7e46540e2b0cf1-Paper.pdf).

## Quantify only what has defensible inputs

When a validated observation model and defensible probabilities exist, let `D` be current evidence, `θ` an uncertain state, `a` an admissible action, and `L(a,θ)` the declared loss. A one-step information-value calculation is:

```text
V(D) = min_a E[L(a,θ) | D]
NetValue(q) = V(D) − E_y[V(D plus outcome y of q)] − cost(q)
```

Cost and loss must share declared units; human interruption, delay, and runner cost cannot be silently mixed. The decision model must include how outcomes affect permissible actions. Positive one-step value does not prove global optimality: complementary checks can be valuable together despite weak individual values. An LLM's self-confidence is not a measured observation model.

**Default without credible probabilities:** maintain an explicit finite set of scenarios `Θ(D)` and explain sensitivity. Where defensible losses exist, a conservative proposed criterion is minimax regret:

```text
regret(a,θ) = L(a,θ) − min_b L(b,θ)
R(D) = min_a max_θ∈Θ(D) regret(a,θ)
GuaranteedReduction(q) = R(D) − max_y R(D+y) − cost(q)
```

Here `b` ranges over the same modeled decision alternatives; policy-forbidden alternatives must not enter the comparator. This one-step expression requires a fixed comparable action model and all modeled outcomes, including inconclusive ones. Dynamic permission changes need a richer sequential model. These bounds cover only declared scenarios; unknown unknowns remain outside them. If cost or loss estimates are unjustified, show alternatives and blockers instead of numbers.

The MVP should therefore use a simpler declared heuristic: follow user priority, prefer a cheap check addressing a mandatory blocker, and break ties deterministically. Label it a heuristic, not “optimal value of information.” Compare it against more elaborate policies before adding mathematical machinery.

## Illustrative numerical decision

Suppose a dependency has one of two API shapes. The following are **invented engineering-minute estimates**, not observations or calibrated probabilities. Both implementation alternatives are otherwise policy-admissible.

| Action | Compatible API | Incompatible API |
|---|---:|---:|
| Direct integration | 2 | 62 |
| Compatibility wrapper | 12 | 12 |

The hindsight minimum is 2 or 12 minutes. Direct integration's regrets are 0 and 50; the wrapper's are 10 and 0. Without further information, minimax regret selects the wrapper, with `R=10`.

A three-minute signature check is assumed to distinguish these two modeled API shapes exactly. After either result, the appropriate implementation has zero regret, so the net guaranteed reduction is `10−0−3=7` minutes. A five-minute general index rebuild that cannot distinguish the shapes has reduction `10−10−5=−5`.

If the signature check can be inconclusive, that outcome retains regret 10; its worst-case reduction becomes `−3`, so the conservative calculation no longer certifies its value. It may still be sensible, but needs another criterion or better evidence. This example demonstrates honest sensitivity, not a claim that checks perfectly reveal software correctness. No result waives unrelated release checks.

## Select context and checks, then schedule them

Use explicit constraints rather than weighted “quality.” Mandatory context consists of the decision, relevant policy, target identity, and conflicting evidence. Retrieve remaining chunks because they discriminate between alternatives. Preserve complementary bundles such as an interface and its caller. If mandatory material exceeds the context budget, split the operation or report overflow. A graph is a candidate generator, not a utility oracle; evaluate context choices by downstream decision accuracy and cost.

Check selection can use a reviewed matrix `a_ij`: check `j` can provide applicable evidence about obligation `i`. A minimum-cost covering plan satisfies:

```text
minimize Σ_j cost_j x_j
subject to Σ_j a_ij x_j ≥ 1 for each selected required obligation i
           x_j ∈ {0,1}
```

This covers **planned observations**, not satisfied requirements. Execution outcomes and criterion-to-assertion scope still require validation. Missing mappings cannot justify skipping mandatory regression checks. Shared setup, complementary assertions, and uncertain durations require richer constraints. Under insufficient budget, expose uncovered obligations; never report a reduced suite as complete acceptance.

Checks and implementation tasks share the scheduling model: prerequisites, source snapshot, duration estimate, agent/test-machine/reviewer requirements, and write claims. Enforce precedence `finish(i)≤start(j)` and resource capacity, including non-overlap for exclusive claims. OR-Tools documents executable interval, precedence, and no-overlap constraints for job-shop scheduling. Its example minimizes makespan under specified deterministic assumptions; it does not predict agent durations or human availability. [OR-Tools job-shop guide](https://developers.google.com/optimization/scheduling/job_shop).

Initially schedule ready tasks in declared priority order with deterministic resource admission. Replan after results and changed estimates. Add bounded solver assistance only when contention warrants it; distinguish feasible from proven optimal. Prefer completion of the next user-selected milestone over optimizing total ticket throughput. The information decision chooses what is worth doing; scheduling determines when feasible selected work can run.

## Challenge the earlier plan

Remove weighted acceptance coverage from the readiness surface. It allows many easy criteria to visually compensate for one decisive unknown, even if a separate gate technically blocks release. Show counts by evidence state and the actual unmet obligations. A percentage may remain a labeled inventory statistic, not a decision authority.

Keep critical-path calculations as lower bounds, not dates. Keep context optimization and test selection as separate constrained consumers of the same decision record; do not pretend token cost, test coverage, task priority, and failure consequences naturally reduce to one scalar. Defer learned failure probabilities and schedule distributions until adequate data and out-of-distribution handling exist.

## Evaluation that could falsify the proposal

Test the simple policy against plain agent/search and against Ag2sa with decision-focused checking disabled, using matched tasks, model versions, tools, budgets, and isolated snapshots. Tune on development repositories; reserve independent tasks/repositories for evaluation. Include ambiguous APIs, stale evidence, conflicting runs, inadequate budgets, and checks that cannot resolve the decision.

Agent-evaluation research identifies cost neglect, weak holdouts, and inconsistent evaluation as sources of misleading conclusions. Ag2sa should report a success–cost frontier and retain failed attempts rather than claiming that a complex planner wins because its best run succeeds. [Kapoor et al., *AI Agents That Matter*](https://arxiv.org/abs/2407.01502).

Measure false acceptance, task success, unresolved decisions, human review time, elapsed time, and total cost per successful task. Report selective coverage alongside error; otherwise abstaining on everything looks safe. Prespecify primary outcomes, meaningful effects, exclusions, stopping rules, and repository/task-level uncertainty analysis. Repeated runs of one task do not become independent task evidence.

Retain predictions, patches, verifier versions, environments, outputs, and adjudication. SWE-bench's harness offers a concrete reference for containerized patch evaluation and distinguishes resolution, unresolved results, and environment-related failure categories. Those engineering practices do not establish Ag2sa's requirement quality, usability, or scientific validity. [SWE-bench evaluation guide](https://www.swebench.com/SWE-bench/guides/evaluation/).

The first falsifiable product claim should be narrow: **on declared tasks, the policy reduces unnecessary checks or decision time without an unacceptable increase in false acceptance.** Until tested, this is a promising design hypothesis, not a proven mathematical advantage.
