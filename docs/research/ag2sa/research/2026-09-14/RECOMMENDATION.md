# A clean successor to AgToosa and Agtoosa2

Research date: 2026-09-14. **Status: research recommendation, not an approved implementation specification.** This document proposes a product and architecture; no successor application has been implemented. Evidence comes from the four pinned source reviews and local tests linked in [README](README.md). Benefits and acceptance targets below are proposals unless explicitly labeled observed.

**My decision**

I would start a new product core in this workspace, with selective migration from the existing projects. I would preserve AgToosa and Agtoosa2 as working references and compatibility sources while the successor earns adoption. I would not attempt a wholesale rewrite of every existing feature or combine all four codebases.

The product promise should be: **“Help your coding agent choose the next useful change, understand its impact, and show reliable evidence that it worked.”** Developers should install one product and work in their existing editor. Complexity belongs behind explicit capability boundaries, with useful defaults and progressively revealed controls.

AgToosa contributes workflow discipline and project ownership. Agtoosa2 contributes an integrated local engine direction. Spec Kit contributes a clear specification methodology and mature composition/adapter ideas. the reference tool contributes a serious code-intelligence reference. None supplies, by itself, the reliable combination of simple onboarding, project state, graph correctness and scientific evidence requested here. That conclusion is an architectural judgment based on the reviews, not a benchmark ranking.

**What the research changed**

| Project | Most useful contribution | What prevents using it unchanged |
|---|---|---|
| [AgToosa](reviews/agtoosa.md) | Repository-owned planning, portable adapters, evidence discipline, reversible installation concepts | A clean one-platform install adds 124 files; an installed proof helper fails because dependencies are absent; several checks validate markers rather than execution |
| [Agtoosa2](reviews/agtoosa2.md) | Python/SQLite engine joining code, tasks, CLI/MCP and UI | All 258 tests pass, yet a callee-only edit loses a call edge, normal indexing bypasses its atomic-snapshot API, and ship can pass with no tests/evidence |
| [Spec Kit](reviews/spec-kit.md) | Structured feature workflow; actual resumable engine, manifests, integrations, extensions and bundles | Semantic checks still depend heavily on agent behavior; a process exit or gate verdict does not establish current artifact correctness; bundle and task-ID contracts need care |
| [the reference tool](reviews/reftool.md) | Broad extraction, provenance, graph navigation and incremental maintenance experience | Reproduced lock/queue races and a Dart false extraction; benchmark configurations and small samples do not establish universal accuracy or developer benefit |

These are different product categories. A test count, feature count or star count cannot compare them fairly. Current Spec Kit is more than templates, the reference tool is more than visualization, and AgToosa has executable controls. Likewise, a repository's use of “verified” does not tell us what was verified.

**Three possible approaches**

| Approach | Advantage | Tradeoff | My choice |
|---|---|---|---|
| Consolidate Agtoosa2 in place | Reuses the most existing integrated code and UI | Existing broad public surface and weak contracts remain migration constraints | Reasonable if short-term repair and compatibility dominate |
| Package Spec Kit plus the reference tool | Fastest demonstration of the combined experience | Multiple runtimes/state models and upstream release contracts; the reference tool runtime dependency conflicts with the previously chosen first-party engine boundary | Useful as a benchmark comparison, not the recommended product |
| New small core with selective ports and importers | Clear ownership, one install and coherent state/evidence contracts | Requires deliberate replacement of foundations and a migration period | **Recommended for the stated clean-start objective** |

I would retain the old systems until a pilot can perform real work better with the successor. The new repository is an opportunity to simplify the contract, not a reason to discard every tested algorithm. If the vertical slice fails to improve onboarding or delivery reliability, continue consolidating Agtoosa2 rather than fund a broad rewrite.

**One product, four internal responsibilities**

```mermaid
flowchart TB
  UI["Editor extension / CLI / local workspace view"] --> API["One versioned service API + MCP adapter"]
  API --> WORK["Work: requirements, decisions, tasks, dependencies"]
  API --> KNOW["Knowledge: source index, citations, impact, context"]
  API --> EVID["Evidence: checks, experiments, approvals"]
  API --> RUN["Execution: adapters, budgets, durable jobs"]
  WORK --> POLICY["Policy evaluates readiness at a specific revision"]
  EVID --> POLICY
  KNOW -. "advisory context with coverage" .-> POLICY
  RUN --> EVID
```

Use a modular monolith: one install, one core service API, several small modules. CLI, MCP and UI call the same operations. No second implementation of lifecycle logic in prompts or JavaScript. The service can run on demand; background indexing is optional. Long-running tests execute in controlled child processes and publish their results through the evidence API.

My initial implementation choice would be **a typed Python core, SQLite, mature parser libraries and a TypeScript editor/UI layer**. That fits the existing implementation knowledge and Python's analysis ecosystem. Package a tested runtime so end users do not have to manage Python. Use JSON Schema for public contracts and compatibility tests. Established SQLite and parser libraries are useful primitives; “zero dependencies” should not require building weaker substitutes. Measure before moving a hot path into Rust. A complete Rust rewrite solely to look modern would add work without demonstrating user value.

Keep team sync, hosted services, external vector stores and remote execution optional. The local experience must work without an account, subscription, model API key, or database server. Runtime/grammar downloads during installation should be explicit; ordinary code indexing should work offline afterward.

**Make authority unambiguous**

1. **Authored project records:** small versioned files for requirements, decisions, tasks, constraints and declared checks. Use stable UUIDs internally and readable aliases such as `AUTH-12`. Markdown carries prose; structured fields carry identity, revision and relationships. Validate edits. An invalid or ambiguous import produces diagnostics and keeps the last valid model.
2. **Recorded evidence:** immutable run manifests and content-addressed outputs: source revision or dirty-tree fingerprint, check ID, command/arguments, environment, start/end, exit code, status, output hashes and scope. Human approval records identify actor and reviewed artifact digest. New content invalidates the relevant approval. A signature establishes origin/integrity within its trust model, not semantic correctness.
3. **Derived knowledge:** source symbols, references, documentation chunks, retrieval indexes and graph projections. Rebuildable SQLite state is disposable. Reindexing cannot erase authored decisions or manufacture evidence.

One UI can join these domains. They must not share implicit write authority. A graph edge saying `VERIFIES` is a traceability link; a passing, correctly scoped execution record is evidence. A completed task is a work-state fact; it is not automatically a passed acceptance criterion.

A possible small repository footprint is `.ag2sa/project.toml`, authored work records created when needed, and a managed editor/agent adapter. Put bulky caches outside Git, keyed by canonical repository/worktree and source snapshot. Keep durable evidence in an explicitly managed local artifact store with export/retention; commit compact manifests or approved evidence where the team chooses. SQLite is a query projection, never the only copy of important project decisions. Durable job ownership, sync cursors and recovery journals need explicitly persisted operational records; they are not disposable index state. Avoid silently growing a required document library in every consumer repository.

**Installation and daily use**

The few-click route should be an editor extension: install → choose repository → choose detected agent → open the workspace. The installer downloads a pinned, integrity-checked core, previews project configuration changes, registers the adapter and runs an installed-artifact health check. A CLI route exposes the same onboarding. Product naming and package availability are not established; the example below is proposed UX, not a command available today:

```text
ag2sa init
ag2sa next
ag2sa verify
```

Do not ask developers to understand graph theory or choose 20 slash commands during setup. Advanced operations remain discoverable through CLI/API. Repeated initialization must be idempotent; upgrades must preserve edits, stage changes and recover after interruption; uninstall removes managed integration while offering an export of project records. Test actual packaged artifacts from outside the source tree on each supported OS, including paths with spaces and restricted network environments.

First-run value should be visible: “Here is your current work, here are the files likely affected, and here is what still needs evidence.” For an existing repository, import existing issues/specs/tests as candidates and show coverage gaps. For a new project, help draft a thin charter, one outcome and a first acceptance criterion. Never auto-invent a large roadmap from a vague request and label it agreed.

I would use three main views: **Work**, **Knowledge**, and **Evidence**. The default Work view answers what is ready, blocked, changed and awaiting a decision. A graph visualization is an investigation tool reached from a task or finding. Opening a dense graph should not be the user's first requirement.

**Project management that understands agent work**

- Track objective → requirement → decision → task → change → check → release with stable identities and explicit ownership. Derive status from facts and policy, not narrative summaries.
- Make “next” choose a ready task from a dependency DAG, explain its blockers and rank by user priority, risk and available evidence. Detect dependency cycles instead of silently guessing an order.
- Record agent/human ownership, worktree and resource claims. Parallelize only when task dependencies and declared write surfaces permit it; revalidate overlaps as plans change. A `[P]` label is an intention, not a lock or guarantee of independence.
- Use optimistic revision checks and durable job IDs so retries cannot create duplicate work or publish stale evidence. Cancellation, timeouts and resumed work must have defined states.
- Integrate GitHub first with immutable external mappings such as repository/node ID plus local UUID. Synchronize only fields with a declared owner, record sync cursors, and present conflicts. Do not deduplicate unrelated features by `T001` alone.
- Provide lightweight and strict policies. Lightweight work proceeds with reasonable recorded assumptions. Strict release boundaries require explicit approvals and evidence where configured. Ask only about consequential missing decisions; avoid ritual question quotas.

The differentiator is the connection between work and engineering evidence, not another generic ticket board. Portfolio dashboards, staffing and billing can remain integrations until demonstrated demand justifies them.

**Knowledge that agents can trust within stated limits**

Start with exact source search and grammar-backed extraction, then add compiler/language-server information when it improves resolution. A grammar understands syntax; it does not solve dynamic dispatch or prove every runtime dependency. Persist unresolved and ambiguous references instead of linking by a coincidentally unique short name. Keep observed structure, imported compiler facts, runtime observations and LLM inferences as separate evidence classes.

Every result should expose source span, source hash/snapshot, parser/version, resolution state and relevant coverage. “No callers found in the indexed static graph” is an honest result; “safe to delete” requires additional evidence. Ambiguous actionable targets should return choices, not select the first while hiding the caveat in metadata.

Build each graph snapshot in staging and publish graph, references, fingerprints and metadata together. SQLite provides transaction mechanisms, but the application must place the whole intended publication inside the transaction. Handle its single-writer constraint explicitly. [SQLite transaction documentation](https://www.sqlite.org/lang_transaction.html).

First make clean builds correct. Incremental updates must equal clean rebuilds after edits, deletions, renames, branch switches and parser upgrades. Preserve reference facts so a target-only change can re-resolve unchanged callers. Interrupted publication must retain an identifiable prior snapshot. Worktrees need separate snapshot identities. Watch events are hints; periodic reconciliation repairs missed filesystem events.

Graph consultation should be automatic at useful workflow points and available through direct commands. On stale or incomplete coverage, fall back to source inspection and show the limitation. A broken optional index should not block writing a spec; missing mandatory release evidence should block that release decision. These are different failure policies.

For context compilation, optimize successful answers and edits under a budget. Include the task, constraints, relevant source, citations and uncertainty. Measure real model tokens where supported; use labeled estimates elsewhere. Compare against competent lexical search and direct file reads, not an inflated “read the whole repository” baseline.

**How Spec Kit and the reference tool fit**

For Spec Kit, I would ship a versioned importer/exporter for a declared subset of constitution/spec/plan/tasks, preserving original IDs, provenance and unmapped fields. Offer an optional upstream extension for teams already using `specify`. Round-trip and upgrade conformance tests should define compatibility. This lets developers retain their existing workflow while the new core owns project and evidence state. A pinned upstream bundle is a faster disposable pilot if speed matters more than independence; keep that tradeoff explicit.

For the reference tool, keep the established preference: **first-party engine, no the reference tool dependency or copied engine**. Use its feature coverage, failure cases and evaluation ideas as reference material. Reuse mature third-party primitives under their own terms. Do not promise a drop-in the reference tool replacement or universal parity until the corresponding inputs, queries and operational cases are tested. the reference tool's current license is Apache-2.0 with historical MIT portions; Spec Kit and AgToosa identify MIT, while Agtoosa2 lacks a root license file despite declaring MIT in metadata. Keep a dependency/notice inventory for any actual implementation reuse; this research does not establish a redistribution decision.

Earlier project research recorded a preference to retain all currently recognized language families in the accuracy milestone. I would preserve their files and publish honest capability tiers. For a new product, I would certify a small set first—Python and JS/TS are practical defaults, with Dart/Flutter considered for the user's existing projects—while clearly labeling other backends experimental. This is a proposed change to release scope, not a claim that the earlier all-language accuracy requirement was satisfied or silently withdrawn. If all-language certification remains mandatory, expand the first milestone's evaluation effort accordingly.

**Scientific and mathematical value**

I would make mathematics serve concrete engineering decisions: dependency scheduling, impact analysis, constrained context selection, meaningful test coverage and experiment comparison. The detailed formulas, assumptions and validation design are in [SCIENTIFIC-METHOD.md](SCIENTIFIC-METHOD.md).

Start with reproducible experiments and automated checks. Record hypotheses, datasets, inputs, seeds, environment, baseline, acceptance tolerance and raw outputs. Integrate property-based testing for invariants; Hypothesis is an example of a tool that generates edge-case inputs from declared properties. [Hypothesis documentation](https://hypothesis.readthedocs.io/en/latest/). Add optional formal modeling for genuinely consequential state machines; TLA+/TLC can check modeled safety and liveness, which is a narrower claim than proving an application correct. [TLA+ tools](https://lamport.azurewebsites.net/tla/tools.html).

Show evidence classes such as measured, inferred, unsupported and stale. Never turn PageRank into a quality score, a heuristic confidence label into a probability, or an evidence hash into a theorem. The initial scientific feature should answer “Did this change improve the measured outcome under comparable conditions?” with reproducible results and uncertainty.

**What I would remove or defer**

Remove mandatory document sprawl, redundant prompt implementations, one giant mutable master-plan authority, uncalibrated quality percentages, blanket parity declarations, and success reporting after failed internal steps. Keep readable documentation, but make it proportional to the decision.

Defer autonomous code deletion/repair, broad media ingestion, cross-repository federation, hosted team synchronization, marketplace breadth and custom theorem engines. These features depend on trustworthy foundations or introduce separate product responsibilities. Add them as optional capabilities only after a demonstrated workflow needs them. There should be no required multi-agent swarm for a small task.

**Delivery sequence and decision gates**

| Stage | Deliverable | Evidence required to continue |
|---|---|---|
| 0. Contracts and evaluation | Work/evidence/knowledge boundaries, import map, independent fixtures, complete user journey | Reviewed scope, explicit acceptance rules and reference cases; current false-success examples become regression cases |
| 1. Useful vertical slice | Install, import/create one task, source context, run declared checks, show readiness through CLI + one agent | Clean install/update/uninstall; edits preserved; false completion rejected; interrupted operations recover; real pilot completes a task |
| 2. Trusted intelligence | Certified parser set, snapshot publication, impact/context, editor views and second agent | Precision/recall with denominators; ambiguity abstention; incremental/full equivalence; real adapter operation; benchmarked latency |
| 3. Measured delivery and science | GitHub sync, dependency planning, reproducible experiments, property checks | No duplicate sync; revision-bound evidence; baseline comparisons; human-review time and task success measured |
| 4. Earned expansion | Additional languages, document/media packs, federation or controlled repair | A validated user need and separate quality gates per capability |

Candidate UX targets: first useful local result within five minutes on a declared reference project/machine; successful clean installation without developer runtime setup; everyday queries within an agreed interactive latency budget; user files unchanged after a canceled update. These are proposed acceptance targets, not achieved measurements. Do not publish a universal token-saving percentage before evaluation.

Measure the successor against plain agent+search, Spec Kit, the reference tool-assisted work, and the current Agtoosa2 workflow under matched tasks/models/budgets. Compare task success, escaped regressions, review time, latency and cost per successful task. Use an initial usability pilot to discover friction; do not treat a handful of tasks as statistical proof. Expand and preregister evaluation before making general benefit claims.

The decision to build should therefore be an approval of a **small, testable first product**: one install, one coherent work model, useful source intelligence, and evidence-backed completion. The existing work supplies lessons and reusable pieces; the successor earns its name by making that journey reliable and easy.
