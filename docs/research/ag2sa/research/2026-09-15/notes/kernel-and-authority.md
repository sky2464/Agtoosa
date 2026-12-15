# A small kernel for authority and inspectable decisions

Research date: **2026-09-15**. Architectural proposal; no application code or new implementation tests. This revises the authority assumptions in the [previous recommendation](../../2026-09-14/RECOMMENDATION.md), using primary research and specifications checked today.

## Recommendation

Make the indispensable core responsible for **identity, evidence admission, deterministic decisions, and guarded state transitions**. Knowledge extraction, scheduling, agent execution and integrations supply inputs through narrow contracts. They cannot mark their own output authoritative simply by returning `success`.

The differentiator is an inspectable answer to “What permits this action, for exactly which revision, and what would change the answer?” This combines established techniques; it is not a new proof system or claim of algorithmic novelty.

## What the previous plan got wrong

The four responsibility boxes were sensible product categories but insufficient module contracts. They did not define which module could change policy, which observations counted, or how a decision remained valid between inspection and action. One service API alone does not settle these questions.

Calling SQLite entirely disposable was also too broad. Derived indexes can be rebuilt; approvals, revoked grants, job ownership and externally acknowledged effects cannot be reconstructed from source alone. Each record needs one explicit authoritative owner, even if several views display it.

The earlier model conflated evidence dimensions in labels such as measured, inferred and stale. These describe method and applicability, not whether admitted observations support or oppose an obligation. A fresh measurement can contradict another fresh measurement. Likewise, “human approval records identify actor” leaves open how that identity was established.

Finally, modularity does not require a generalized plugin ecosystem, separate services, event sourcing, or a policy programming language in the first release. All would add contracts before the product has demonstrated which ones change independently.

## Five primary sources and bounded implications

| Source and date | What it actually establishes | Design implication, not a source claim about Ag2sa |
|---|---|---|
| Parnas, *On the Criteria To Be Used in Decomposing Systems into Modules*, CACM, December 1972; [paper transcription](https://www.cs.lafayette.edu/~gexia/cs301/resources/parnas.html), “The Criteria” and conclusion | Modules should hide difficult or changeable design decisions, rather than merely mirror processing steps. The university-hosted transcription warns that it may contain transcription errors. | Hide storage layout, evidence admission, policy interpretation and process execution behind separate interfaces; do not share mutable tables. |
| Saltzer and Schroeder, September 1975; [authors’ hosted text, design principles](https://www.mit.edu/~Saltzer/publications/protection/Basic.html) | Small mechanisms, permission-based defaults, complete mediation and least privilege are protection-design principles, not guarantees of a flawless system. | Concentrate authoritative mutations in a small path that rechecks authorization; describe the actual protection boundary honestly. |
| W3C, [PROV-DM](https://www.w3.org/TR/2013/REC-prov-dm-20130430/), Recommendation, 30 April 2013, §2.1 | Provenance relates entities, activities and responsible agents; recording use and generation alone is insufficient to establish derivation. | Record artifact, run and issuer separately. A link between a check and criterion requires a declared interpretation, not just co-occurrence. |
| SLSA, [v1.2 Build: Verifying artifacts](https://slsa.dev/spec/v1.2/verifying-artifacts), approved specification, accessed 2026-09-15 | Verification binds artifact digest, provenance, recognized builder and expected parameters; trust in the build platform remains an assumption. | Receipt format, integrity, trusted origin and adequacy are separate tests. Reusing its principles does not confer a SLSA level. |
| Cedar, [Authorization](https://docs.cedarpolicy.com/auth/authorization.html), current documentation accessed 2026-09-15, “Algorithm” and “Discussion” | Default deny and forbid-overrides coexist with skip-on-error; diagnostic errors are returned, and applications may impose stricter handling. | Never assume that choosing a policy engine automatically makes readiness fail closed. Required readiness-rule errors must remain explicit and block the guarded transition. |

These sources support boundaries and semantics. They do not establish productivity gains, the best implementation language, or a need to adopt their complete frameworks.

## Minimal kernel vocabulary and operations

Use six record families, with schema versions and stable IDs:

| Record | Minimum purpose |
|---|---|
| **Subject** | Repository/worktree, source snapshot digest, and exact requirement/artifact revision being evaluated. Include dirty inputs and declared environment dependencies. |
| **Obligation** | Predicate/check definition, applicability, required evidence class and mapping revision. Human judgment may be the declared method. |
| **Receipt** | Immutable observation: subject, obligation/check version, issuer, origin class, run status, observation, output digests and environment. Imported narrative is not a captured run. |
| **Grant** | Attributed approval or exception, exact subject/action scope, validity conditions and revocation reference. Actor attribution comes from the host identity channel, not an arbitrary JSON field. |
| **Policy** | Versioned required obligations, admission rules, authorized actors and exception rules. Policy modification itself requires authorization. |
| **Decision** | Input-set digest, policy/evaluator version, explicit evaluation time, rule results, supporting/opposing references, diagnostics and disposition. |

Keep work-item titles, priorities and parser internals outside this vocabulary. Kernel clients use opaque subject references and typed predicates, not graph-table coordinates.

Five operation families suffice initially: `read_snapshot`, `propose_change(expected_revision)`, `record_receipt`, `evaluate`, and `apply_transition(decision_id, expected_revision, idempotency_key)`. Grants and policy amendments enter through authorized change proposals. A runner may submit receipts; it cannot issue human grants. An indexer may publish derived observations; it cannot change acceptance requirements.

`evaluate` is pure over a materialized input set: no subprocesses, network fetches, implicit current time or database mutation. Missing inputs produce diagnostics. The decision is an explanation, not a reusable bearer credential. `apply_transition` checks caller authority, policy/grant validity and expected revisions again, then commits a local state change and operation record together.

For an MVP, definitions remain versioned project files; the kernel owns durable receipts, grants and decisions in a local transactional store with explicit export/backup. Derived graph data lives separately. Persist and verify output blobs before committing their references; interrupted staging may leave collectable orphan blobs, never a passing receipt pointing to absent evidence. Do not build a distributed event log to solve this local problem.

## Four evidence states, with separate applicability

For one precisely scoped obligation and admitted evidence set, retain two bits:

`state = (support_present, opposition_present)`

| Pair | Meaning | Default for a required obligation |
|---|---|---|
| `(0,0)` | Unknown: no admissible observation either way | Not ready |
| `(1,0)` | Supported under the declared method | Eligible for policy evaluation |
| `(0,1)` | Opposed under that method | Not ready |
| `(1,1)` | Conflict: both kinds remain | Not ready; explain disagreement |

This is an established four-valued evidence pattern expressed as a pair of booleans, not a probability or proof of natural-language truth. Each bit retains its receipt references. A sampled passing test supports only its declared tested obligation; it does not prove a universal claim.

Joining admitted observations uses componentwise OR: commutative, associative and idempotent. Thus arrival order and duplicate delivery do not erase disagreement. Qualification precedes joining: compare the same predicate, revision and scope; an old-version failure need not contradict a new-version pass. A timeout is normally unknown/infrastructure failure, unless the obligation explicitly concerns a timeout bound.

Freshness, trust and applicability remain separate fields. Stale receipts remain historical records but cease to qualify for the current decision. Supersession and revocation require explicit rules and references. This means the evidence accumulator is monotone within a fixed admitted set, while current readiness is intentionally non-monotone when inputs, authority or policy change. Do not claim convergence of release decisions merely because evidence merging is order-independent.

## Six invariants and revealing failure cases

1. **No authority amplification.** An index, imported document or runner receipt cannot mint approvals or weaken policy. Test an importer containing a fabricated `approved_by` field: preserve it as untrusted source content, never a grant.
2. **Exact applicability.** Every qualifying observation binds the relevant source, check and mapping revisions. Test an unchanged source commit with changed untracked config or test implementation: previous evidence must not silently qualify.
3. **No empty or erroneous success.** Zero required obligations yields “unconfigured,” not release-ready. A missing required evaluator, malformed input or evaluation error blocks that boundary; unrelated advisory failures need not block development.
4. **Conflicts survive ingestion.** Reordered and duplicated receipts produce the same support/opposition sets. A later green result cannot erase a comparable red result without an explicit rerun/supersession policy.
5. **Decision and action agree.** Modify policy or revoke approval between evaluation and apply: reject the stale decision and explain which dependency changed. External deployment additionally needs immutable payload targeting; a local database transaction cannot make a remote effect atomic.
6. **Recovery does not fabricate completion.** Crash before receipt publication, after local commit, or after an external acknowledgement. Repeated local operations return the recorded result; ambiguous remote operations enter reconciliation. Do not promise exactly-once remote execution without a cooperating remote protocol.

The threat boundary matters: a cooperative local kernel cannot stop a process with the same filesystem privileges from editing its database or bypassing its CLI. It can provide consistency, attributable capture and detectable mismatches. Hostile-runner protection requires isolated execution and protected credentials/storage; signatures with agent-readable keys do not create that separation.

## MVP and later expansion

**MVP:** one local runner, one adapter, a small fixed set of typed policy rules, four-state displays, revision-bound receipts, attributable local grants, and an `explain` view showing the complete rule trace and missing inputs. A second UI must consume the same decisions. Test the six invariants before adding more integrations.

An immediately useful explanation is: “Release blocked: tests support revision A, review approves B, and required migration check has no valid run.” Offer concrete next actions without claiming that they are globally minimal or will necessarily make the release pass.

**Later:** remote attestations, independently protected reviewers, optional policy-language adapters, richer provenance export and incremental decision recomputation. Cache only with a dependency key covering subject, policy, mapping, evidence-set, trust state and relevant time validity; invalidate affected decisions when those dependencies change.

Scale by keeping the kernel independent of parser/model/UI choice and bounding receipt/input sizes, not by starting with microservices. Preserve the first-party knowledge engine boundary. The primary success criterion is fewer false completions and faster resolution of blocked decisions under a controlled pilot—not more graph types or more elaborate assurance terminology.
