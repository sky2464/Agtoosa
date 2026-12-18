# Ag2sa: a smaller core with stronger reasoning

Research revision: **2026-09-15**. This is a proposed product and architecture, not an approved implementation specification or a claim of implemented capabilities. It supersedes the architectural direction in the [first recommendation](../2026-09-14/RECOMMENDATION.md); the original repository observations remain tied to their recorded commits.

## The product I would build

**A local engineering workspace that tells a developer what changed, what remains uncertain, which action would help next, and what justifies completion.**

Its distinctive value should come from connecting project decisions to reproducible evidence. Spec writing, source intelligence, agent execution and experiments become cooperating capabilities around that small purpose. A developer should benefit with one task, one acceptance criterion and one check, before needing a knowledge graph or a model account.

The earlier proposal had the right direction but too many responsibilities arriving together. I would now make the core useful without indexing, add trustworthy source context next, and make advanced optimization earn its place through measurement. This is a stronger clean start because its essential behavior is smaller and more precisely defined.

The mathematical ingredients below are established ideas. Their integration into this workflow is a product hypothesis, not a claim of a novel theorem or a proven competitive advantage.

## What changes from the first plan

| Earlier direction | Revised decision | Reason |
|---|---|---|
| Work, Knowledge, Evidence and Execution modules | A pure decision core, a local host, optional providers and thin interfaces | Product categories alone do not specify authority, dependencies or replaceability. |
| Broad intelligent workspace as the first slice | One criterion → captured check → explained decision → guarded completion | Establish a useful, testable center before expanding the product. |
| Fresh/measured/inferred labels | Separate applicability, origin, method and support/opposition | Fresh evidence can still conflict; an inference is not a measurement. |
| Weighted acceptance coverage as a diagnostic | Counts and named unmet obligations; no readiness percentage | A large number of passing minor checks must not hide one mandatory failure. |
| General incremental graph foundation | Cached file parsing, full resolution, atomic publication first | Reduces invalidation complexity while retaining an optimization path. |
| “Next” as task ranking | “Next” selects useful work or an observation that could change a decision | Sometimes a small check or human decision prevents substantial wasted work. |
| Broad SQLite/projection language | Explicit durable records, authored files and disposable indexes | Recovery must preserve approvals, receipts and unfinished operations. |
| Sophisticated mathematical features | Simple deterministic rules first; optional measured optimization later | Avoid uncalibrated scores and algorithms whose inputs are guesses. |

## 1. Modularity means narrow contracts and explicit ownership

Use one packaged modular application. Split modules at decisions likely to change independently: policy interpretation, persistence/process execution, extraction methods and presentation. This applies information hiding without requiring a service for each module. [Parnas, 1972, university-hosted transcription](https://www.cs.lafayette.edu/~gexia/cs301/resources/parnas.html).

```mermaid
flowchart TB
  UI["CLI / editor / MCP"] --> HOST["Local host: identity, storage, jobs, guarded mutations"]
  HOST --> CORE["Pure core: admission, evaluation, explanations"]
  HOST --> PROVIDERS["Optional providers: source facts, checks, experiments, imports"]
  HOST --> DURABLE["Durable receipts, grants and operation records"]
  HOST --> FILES["Versioned project definitions"]
  PROVIDERS --> CACHE["Disposable derived artifacts"]
```

| Boundary | Owns | Contract |
|---|---|---|
| Decision core | Input validation, evidence admission, rule evaluation, explanation | Values in, decision plus diagnostics out; no I/O or implicit clock. |
| Local host | Actor attribution, snapshots, durable transactions, process capture, retries | Mediates every authoritative mutation; rechecks revision and permission. |
| Providers | Parsing, compiler-index import, check adapters, experiment analysis | Return typed artifacts or receipts with provenance and limitations. |
| Interfaces | Onboarding, commands, views, agent protocol | Invoke the same host operations; do not reimplement policy in prompts. |

Start with internal interfaces and contract fixtures, not a public plugin marketplace. A provider can be replaced without a database migration in the decision core. A UI can be replaced without changing readiness. The core can be exercised entirely in memory. Those are practical tests of modularity.

Use six small record families: **Subject, Obligation, Receipt, Grant, Policy, Decision**. A subject identifies the exact thing evaluated; an obligation specifies what must be established and by which method; a receipt records an observation; a grant records attributed permission; a policy defines admission and requirements; a decision records the evaluated basis and explanation. Work items retain ordinary titles, priorities and ownership outside the core.

Five operation families are sufficient initially: read a snapshot, propose a revision-checked change, record a receipt, evaluate, and apply a guarded transition. They are internal contract sketches, not a commitment to five public endpoints. A parser can supply facts; it cannot issue a review approval. A runner can record a result; it cannot weaken its acceptance criteria.

Keep the current typed Python/SQLite direction for the prototype. Validate a bundled runtime on clean supported operating systems before committing the release packaging. TypeScript can serve the editor interface. A language change needs measured packaging, reliability or performance benefits; “modern” is not a sufficient reason to rewrite the core in Rust. These are proposed implementation choices, not verified platform benchmarks.

## 2. Give evidence an exact, deliberately modest meaning

For a particular obligation, subject and admitted evidence set, retain two independent bits:

`E(o) = (support_present, opposition_present)`

| State | Interpretation | Default treatment at a required boundary |
|---|---|---|
| `(0,0)` unknown | No qualifying observation either way | Explain what is missing. |
| `(1,0)` supported | Qualifying support, no qualifying opposition | Eligible for the remaining policy checks. |
| `(0,1)` opposed | Qualifying opposition, no support | Explain the failure. |
| `(1,1)` conflicting | Both are present | Preserve and expose the disagreement. |

The four-state distinction draws on established four-valued reasoning. Our initial design uses its information representation, **not a general FDE inference engine**. In particular, our readiness policy accepts support without opposition; it does not adopt FDE's designated-value rules. [Sutcliffe, Pelletier and Hazen, 2018](https://cdn.aaai.org/ocs/17599/17599-77711-1-PB.pdf).

Admitted observations merge by componentwise OR. This operation is associative, commutative and idempotent: duplicate or reordered delivery does not erase a failure. Keep the receipt references behind each bit. The states describe evidence under a declared method, not probabilities and not universal truth.

Admission happens first. Compare the same predicate, relevant input revision, environment and scope. An old-version failure does not automatically contradict a new-version pass. A timeout normally supplies no result unless the obligation is itself a time limit. An aggregate statistical requirement needs an explicit evaluator over its trial set; individual noisy trials must not be misclassified as contradictory universal claims. Supersession, rerun and exception rules must be explicit, attributable and visible.

For the initial strict policy, define:

`Ready = Configured ∧ InputsComplete ∧ GuardsValid ∧ ∀o∈Required: E(o)=(1,0)`

`Configured` requires a nonempty declared required set; an empty setup displays **Unconfigured**. `InputsComplete` means the evaluator received the complete input set required by that policy, not that every possible software defect is covered. Guards include applicable approval, subject identity, current policy and authority state, and successful evaluation of required rules. Development can continue while a release boundary is blocked.

“Supported” means the declared evidence rule was met. The quality of the specification and adequacy of its checks remain explicit assumptions. A hash establishes identity; an attestation establishes a statement's origin within a trust model; neither establishes that the software is correct. Provenance and artifact-verification standards inform the receipt structure. [W3C PROV-DM](https://www.w3.org/TR/2013/REC-prov-dm-20130430/), [SLSA artifact verification](https://slsa.dev/spec/v1.2/verifying-artifacts).

Keep v1 policy rules typed, bounded and acyclic. Reject circular justification and required-rule errors. Do not introduce an arbitrary policy language before the concrete rules stabilize; even an established authorization engine may have error semantics that need an application wrapper. [Cedar authorization semantics](https://docs.cedarpolicy.com/auth/authorization.html).

## 3. Treat verification dependencies like build dependencies

The useful connection is that both a computed index and a readiness decision become stale when their relevant inputs change. The implementation should make those dependencies inspectable. Build-systems research separates scheduling from deciding whether a result must be rebuilt; we should preserve that distinction. [Build Systems à la Carte](https://www.microsoft.com/en-us/research/wp-content/uploads/2018/03/build-systems-final.pdf).

For deterministic derived artifacts, use a canonical fingerprint of schema, producer/version, options and input fingerprints. For a decision, the basis additionally includes requirement/check mappings, policy/evaluator version, admitted evidence, authority state and relevant time conditions. Identical source code with a changed policy is a new decision basis.

Evidence about execution requires a captured subject and environment. V1 should conservatively bind checks to the complete declared workspace/input snapshot. Narrow reuse to a smaller dependency closure only when the collector is known to cover those dependencies. An incomplete source call graph cannot justify skipping a required test. LLM calls and tests produce observed runs; they are not assumed deterministic just because the command text matches.

Keep **three distinct relation types**:

- Source relations can contain recursion and import cycles.
- Computation dependencies form a staged DAG in v1.
- Task prerequisites form a DAG; write conflicts are additional resource constraints.

Do not infer task precedence from call edges or approvals from graph reachability. All three can be displayed together with visible edge types, while retaining different APIs and semantics.

For source intelligence, implement: inventory → cached file facts → complete symbol catalog → complete resolution → staged publication. Track raw unresolved and ambiguous references. File additions, deletions, search namespaces, manifests and options are inputs too: a newly added module may resolve an unchanged caller. These lessons are supported by Skyframe's explicit dependency treatment. [Bazel Skyframe](https://bazel.build/reference/skyframe).

The first correctness target is `normalize(incremental(S, change)) = normalize(clean(S + change))`, including diagnostics and coverage. This catches cache errors; independent compiler/golden fixtures are still needed to catch defects shared by both paths. Later, unchanged semantic outputs can stop propagation, following the principle illustrated by Salsa's backdating. [Salsa algorithm](https://salsa-rs.github.io/salsa/reference/algorithm.html).

## 4. Make decisions explainable and actions revision-safe

A decision should answer: **which obligations, which receipts, which rules, which unresolved conditions, and which changes would require reevaluation?** Save that basis with the decision. A decision record is an explanation, not a permanent permission token. The in-toto verification-summary format is a useful interoperability reference for binding evaluation to a subject, verifier and policy; adopting it does not create trust by itself. [in-toto VSA](https://github.com/in-toto/attestation/blob/main/spec/predicates/vsa.md).

Before applying a completion/release transition, the host checks caller authority and that the evaluated revisions and grants remain current. Commit a local mutation and its idempotency record together. Persist and verify output blobs before committing receipts that reference them. Crash recovery must distinguish an unfinished job, a finished local operation and an uncertain remote effect.

An external deployment is outside a local database transaction. Target an immutable artifact, use the remote API's idempotency contract where available, and reconcile uncertain outcomes. Never promise exactly-once remote execution from a local job ID. [AWS on safe retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

Similarly, a database revision check cannot freeze a mutable filesystem. Execute consequential checks against a captured immutable input set or isolated checkout. If the workspace changes afterward, the receipt still describes its old subject. Indexing may tolerate a labeled captured manifest, but must not claim a globally atomic filesystem observation from ordinary file-by-file reads.

Authored definitions belong in versioned project files; durable receipts, grants and operations belong in an explicitly backed-up/exportable local store; indexes are disposable. Store actor identity through the host's actual identity channel. A same-user agent with unrestricted filesystem access can bypass or modify local records: the initial product provides consistency and traceability, not a hostile-process security boundary. Isolated runners and protected signing/storage are a separate optional deployment tier.

For future collaboration, immutable observations can be merged; “all required evidence is now present” and “this grant has not been revoked” depend on completeness and authority. My design inference from CALM is to give guarded decisions an explicit authoritative snapshot/epoch instead of assuming that conflict-free data merging grants release permission. [Keeping CALM](https://arxiv.org/abs/1901.01930).

## 5. Make “next” useful before making it clever

The everyday loop becomes:

**Choose an outcome → identify its blocking decision → inspect evidence → choose a useful action/check → record the result → reevaluate.**

V1 should use an explainable ordering: user priority, dependency/resource feasibility, unresolved mandatory obligations, then estimated check cost with a stable tie-break. Missing cost estimates stay unknown. The user can always override suggestions. A human clarification is appropriate when it changes the requirement; a test run is appropriate when observation can settle it. Do not spend tokens answering a question that has no effect on the next decision.

Later, conditional on defensible probabilities and loss estimates, evaluate a check by expected reduction in decision loss minus its cost:

`Net(q) = V(D) − E_y[V(D ∪ {(q,y)})] − cost(q)`

Here `V(D)` is the minimum expected loss among currently admissible actions. Costs must use comparable units, outcome probabilities must include failure/inconclusive outcomes, and hard policy requirements remain constraints. Without trustworthy probabilities, use explicit scenarios or remain with the heuristic; do not call arbitrary weights “Bayesian.” The value-of-information idea is established, while applying it successfully here remains to be evaluated. [Howard, 1966, abstract access](https://ieeexplore.ieee.org/document/4082064/).

Other mathematics should have similarly limited jobs:

| Method | Useful question | Boundary |
|---|---|---|
| Dependency DAG and critical path | What can run now; what is the precedence-only lower bound? | Estimates, shared resources and changes prevent guaranteed delivery dates. |
| Set cover over declared check mappings | Which checks cover required observation targets at low cost? | Coverage does not predict passing; inferred mappings cannot silently weaken mandatory checks. |
| Resource-constrained scheduling | Which feasible checks/tasks can run together? | Solver failure needs a simple fallback; add a solver only when measured queues justify it. |
| Controlled experiments and uncertainty estimates | Did the change improve a specified outcome? | Record datasets, trial structure, noise, exclusions and stopping rules. |

Constraint scheduling is a mature optional primitive, not a reason to invent a scheduler. [OR-Tools job-shop example](https://developers.google.com/optimization/scheduling/job_shop). Detailed assumptions, a worked decision example and evaluation design are in [decision-and-evaluation.md](notes/decision-and-evaluation.md).

Scientific use should reuse the same records: a hypothesis becomes an obligation, an experiment yields receipts, an analysis produces a scoped conclusion, and a human decides the consequence. Include data/code/environment hashes, seeds when meaningful, units, numerical tolerances, raw outputs and method versions. Optional providers can run symbolic checks, dimensional analysis, numerical residual checks or property-based tests. None requires a general mathematical engine inside the core, and a numerical tolerance check must not be presented as a symbolic proof.

## 6. Keep the experience small while preserving breadth

The default view should show **current outcome, next action, blockers and supporting evidence**. Source maps and experiment details open in context. Avoid making a graph dashboard the entry point.

The proposed onboarding is: install → choose repository → inspect detected configuration → capture the first useful check. No account or model key is needed for the local core. Initialization previews file changes and is repeatable; upgrading preserves edits and can recover; uninstall offers an export of durable records. Validate installed artifacts outside the source checkout on each supported OS. “A few clicks” and “first useful result within five minutes” are acceptance targets to test, not present capabilities.

Only a minimal project definition is required initially. Import existing specifications as drafts, preserve original content and unknown fields, and identify any missing acceptance mapping. Spec Kit compatibility should be versioned and tested for a declared import/export subset. Imported text cannot mint approvals. Keep the first-party knowledge engine: the reference tool remains a benchmark and source of comparison cases, with no runtime dependency or copied engine. The original pinned reviews support those choices: [Spec Kit](../2026-09-14/reviews/spec-kit.md), [the reference tool](../2026-09-14/reviews/reftool.md).

Preserve the intended language breadth through an explicit capability catalog: recognized, parsed, resolved, and evaluated on held-out fixtures. These are separate claims. The earlier all-current-languages accuracy requirement is not silently relaxed: it remains a release-scope decision. A limited-language pilot can test the architecture, but cannot count as completion of the broader requirement. A SCIP importer may consume language-tool facts, with source binding and coverage validation; a standard interchange format does not certify semantic accuracy. [SCIP schema](https://github.com/scip-code/scip/blob/main/scip.proto).

## 7. Scale by measuring work and separating contention

| Stage | Architecture | Trigger for more complexity |
|---|---|---|
| Single developer/worktree | One host; bounded jobs; cached parsing; full resolution; local SQLite writer queue | Establish correctness and an interactive latency baseline. |
| Larger local project | Parallel parsing; cancellation/backpressure; indexed queries; output-based invalidation | Profiling shows which stage exceeds the agreed budget. |
| Multiple worktrees | Separate active stores; optional shared immutable artifact cache | Measured duplication justifies the shared cache; identities remain worktree-specific. |
| Team operation | Local reads plus a service for shared authority and guarded transitions | Actual simultaneous multi-host writes or protected-review requirements. |

SQLite WAL still has one writer and local-host constraints; keep write transactions short and monitor checkpoint behavior. Do not put the shared writable database on a network filesystem. Durability settings must follow the record's recovery requirements. [SQLite WAL documentation](https://www.sqlite.org/wal.html).

Initial **candidate performance budgets**, measured on a declared reference machine/repository, are p95 ordinary queries under 300 ms, p95 edit-to-usable-index under 2 seconds, and local resident memory under 1 GiB. These are profiling triggers, not demonstrated capacity or universal promises. Measure cold start, install size, repository size, queue delay, storage growth and cost per useful check as well. Agree different budgets for large repositories instead of inventing one file-count threshold.

Fine-grained resolution, a remote database, distributed scheduling and graph storage arrive only after a specific measured need. Local ownership and offline access are product properties; adopting CRDTs everywhere is not a prerequisite. [Ink & Switch, Local-first software](https://www.inkandswitch.com/essay/local-first/).

## 8. Delivery gates and reasons to stop

| Gate | Small deliverable | Evidence required to continue |
|---|---|---|
| A. Contract model | Six records, fixed policy, reference cases | No empty success; conflict preservation; stale evidence/grants rejected; no authority created by imports. |
| B. Useful local core | One task/check/runner/adapter, explained completion, export/recovery | Clean packaged installation; true process status; immutable subject binding; crashes/retries do not fabricate completion. |
| C. Trustworthy context | First-party index, source links, explicit ambiguity and coverage | Clean/incremental equivalence; independent semantic fixtures; target-only edits/additions/deletions and worktrees covered. |
| D. Better daily decisions | Editor journey, “next,” reproducible experiment receipts | Controlled pilot measures successful outcomes, false completions, human time, cost and intervention rate. |
| E. Earned expansion | Additional certified languages, team features or optimizers | User need plus measured benefit and a separate compatibility/correctness gate. |

Keep the first product below these scope boundaries: no custom theorem prover, general policy DSL, mandatory vector database, distributed event platform, broad media pipeline, self-repair agent swarm or plugin marketplace. A provider earns inclusion by improving a declared workflow and honoring the core contracts.

Compare against competent agent-plus-search, Spec Kit, the reference tool-assisted work and the existing Agtoosa2 workflow. Match tasks, model versions, budgets and environments; use held-out tasks, record failures, and include an ablation with decision guidance disabled. Report false-acceptance rate **alongside** useful completion/coverage so refusing everything cannot look successful. Agent-evaluation literature supports careful cost and validity treatment; it does not establish a benefit for this proposal. [AI Agents That Matter](https://arxiv.org/abs/2407.01502), [SWE-bench evaluation guide](https://www.swebench.com/SWE-bench/guides/evaluation/).

If the core cannot improve explanation and prevent the observed false-completion cases with acceptable friction, revise it before adding intelligence. If the pilot shows no practical improvement over simpler tooling, consolidate existing Agtoosa2 capabilities instead of expanding the rewrite.

## What has actually been checked

The earlier dossier contains pinned repository snapshots and concrete failure probes; this revision adds primary-source research, three independent architectural reviews, and a small [executable logic model](evidence/logic-model.py). Its [recorded output](evidence/logic-model.json) checks 256 algebra-law instances and all 1,024 combinations of two four-state obligations with six Boolean guards. It also demonstrates empty-set, positive-only and stale-basis counterexamples and a tiny exact set-cover example.

Those checks validate the behavior of that finite illustrative model only. They do not prove application correctness, validate a statistical model, demonstrate scalability, or establish productivity gains. The proposed runtime, interface, packaging and migration remain to be implemented and tested. [Research sources and access limits](SOURCES.md).
