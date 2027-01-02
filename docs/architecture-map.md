# Architecture map

Every module of the framework with its purpose. `agtoosa arch-map check` fails when this drifts from the code.


## agtoosa

- `agtoosa/__main__.py` — Package entrypoint allowing execution via `python3 -m agtoosa` or direct script execution.

## agtoosa/benchmark

- `agtoosa/benchmark/analyzer.py` — Statistical Performance Regression Analyzer (DEV-032 / Stage 32).
- `agtoosa/benchmark/baseline.py` — Baseline Snapshot Store for Performance Benchmarking (DEV-032 / Stage 32).
- `agtoosa/benchmark/claims.py` — Claim ledger check for measured claims (DEV-282 AC-4).
- `agtoosa/benchmark/context_bench.py` — Measured context benchmark: graph context packets versus raw file reading (DEV-282).
- `agtoosa/benchmark/harness.py` — Automated AST Benchmark Harness Engine (DEV-032 / Stage 32).
- `agtoosa/benchmark/models.py` — Domain models for Continuous Performance Benchmarking (DEV-032 / Stage 32).
- `agtoosa/benchmark/retrieval_bench.py` — Reproducible retrieval-quality benchmark on public memory datasets (DEV-324).
- `agtoosa/benchmark/scale_gate.py` — Offline scale gate for the production parser and SQLite graph (DEV-382).
- `agtoosa/benchmark/workflow_friction.py` — What Agtoosa's workflow adds to a change, measured on paired scripted runs (DEV-418).

## agtoosa/c4

- `agtoosa/c4/generator.py` — C4 Architecture-as-Code Synthesizer Engine (DEV-028).
- `agtoosa/c4/sync.py` — Live C4 Documentation Sync Engine & CI Architecture Linter (DEV-028).

## agtoosa/cli

- `agtoosa/cli/attest_cmd.py` — CLI command handler for agtoosa attest (DEV-038 / Stage 38).
- `agtoosa/cli/build_cmd.py` — ``agtoosa build`` and ``agtoosa task add`` (DEV-228).
- `agtoosa/cli/c4_cmd.py` — CLI command handlers for C4 Architecture-as-Code & Live Diagram Sync (DEV-028).

## agtoosa/cli/commands

- `agtoosa/cli/commands/agents.py` — Skills, agent setup and hooks.
- `agtoosa/cli/commands/autonomy.py` — Operator controls for unattended work.
- `agtoosa/cli/commands/delivery.py` — Work handoffs, proof, contracts and delivery.
- `agtoosa/cli/commands/exploration.py` — Knowledge ingestion, documentation and queries.
- `agtoosa/cli/commands/graph.py` — Graph operations.
- `agtoosa/cli/commands/onboarding.py` — Adapters, onboarding and release configuration.
- `agtoosa/cli/commands/operations.py` — Planning, project hygiene and operations.
- `agtoosa/cli/commands/project.py` — Top-level build, task and status commands.
- `agtoosa/cli/commands/quality.py` — Context, review, CI and benchmarks.
- `agtoosa/cli/commands/runtime.py` — Telemetry, refactoring, architecture and server tools.
- `agtoosa/cli/commands/tooling.py` — Developer tools and integrity checks.
- `agtoosa/cli/commands/workflow.py` — Policy, verification and the story lifecycle.
- `agtoosa/cli/commands/workspace.py` — User preferences, knowledge and workspace management.

## agtoosa/cli

- `agtoosa/cli/contracts_cmd.py` — ``agtoosa contracts list|check``: the published file formats and a checker for any file in one of them (DEV-335).
- `agtoosa/cli/delivery_cmds.py` — handoff, import, lane, registry, catalog, tracker, baseline, drift and interchange commands (DEV-234 to DEV-240).
- `agtoosa/cli/evidence_cmd.py` — ``agtoosa evidence status|run|claim|check`` (DEV-217).
- `agtoosa/cli/flow_cmds.py` — checkpoint, hello, budget, roles and workspace commands (DEV-180, 181, 182, 188, 261).
- `agtoosa/cli/graph_cmd.py` — CLI command implementations for agtoosa graph subcommands.
- `agtoosa/cli/guard_cmd.py` — CLI command handler for agtoosa guard (DEV-024 / Stage 24).
- `agtoosa/cli/help_cmd.py` — Six commands up front, everything else one step away (DEV-290).
- `agtoosa/cli/hook_cmd.py` — ``agtoosa hook`` — agent-host hook entrypoint and installer (DEV-200).
- `agtoosa/cli/hygiene_cmds.py` — `deps`, `structure` and `compliance` commands (DEV-206, DEV-207, DEV-208)
- `agtoosa/cli/insight_cmds.py` — ingest, evidence, decide, level, override and scaffold commands (DEV-210, 218, 219, 221, 223, 254).
- `agtoosa/cli/intake_cmd.py` — ``agtoosa init``, ``goal`` and ``status readiness`` (DEV-226).
- `agtoosa/cli/knowledge_cmds.py` — content, investigate and ledger commands (DEV-067, 068, 069).
- `agtoosa/cli/lifecycle_cmd.py` — CLI command implementations for lifecycle commands (context compile, review, ship).
- `agtoosa/cli/main.py` — Main command-line entrypoint for AgToosa.
- `agtoosa/cli/next_cmd.py` — ``agtoosa next`` — run exactly one lifecycle phase (DEV-225).
- `agtoosa/cli/observability_cmd.py` — CLI commands for runtime observability and telemetry heatmaps (DEV-017 / Stage 17).
- `agtoosa/cli/offboard_cmd.py` — ``agtoosa offboard``: list what setup added to a project, then remove it after a yes (DEV-344).
- `agtoosa/cli/onboard_cmd.py` — ``agtoosa onboard``: one-command setup for a new or existing repository (0.0.3).
- `agtoosa/cli/ops_cmds.py` — Operations commands: economics, queue, live-status, maintainer, agent-memory (DEV-248 to DEV-252). All local, no network.
- `agtoosa/cli/output.py` — Shared ``--format`` handling for commands that follow the exit-code contract (DEV-244, DEV-245).
- `agtoosa/cli/phase_cmds.py` — ``ship --release|retro``, ``revert``, ``debug`` and ``qa`` (DEV-229, DEV-230, DEV-231).
- `agtoosa/cli/plan_cmds.py` — ``agtoosa plan ...``: dependencies, schedule, capacity, views, estimates, what-if, import/export, report, rules, advice.
- `agtoosa/cli/platform_cmds.py` — ``adapters``, ``migrate``, ``status plan|git`` and ``doctor`` (DEV-233, DEV-242, DEV-241, DEV-253).
- `agtoosa/cli/policy_cmd.py` — ``agtoosa policy init|show|check|migrate`` (DEV-237).
- `agtoosa/cli/progress.py` — Progress display for long index runs (DEV-347).
- `agtoosa/cli/proof_cmds.py` — ``agtoosa scenario``, ``proof`` and ``product-truth`` (DEV-336). Exit codes: 0 good, 1 a problem was found, 3 unusable input.
- `agtoosa/cli/refactor_cmd.py` — CLI commands for autonomous architecture refactoring (DEV-019, DEV-020, DEV-022).
- `agtoosa/cli/registry.py` — Compose the CLI in help order without adding dispatch metadata to parsed arguments.
- `agtoosa/cli/release_cmd.py` — ``agtoosa release`` and ``agtoosa ship <version>``: tie the Master-Plan to versions (DEV-343).
- `agtoosa/cli/scan_cmd.py` — ``agtoosa scan``: scan a repository you do not own into a graph and report (DEV-283).
- `agtoosa/cli/setup_cmds.py` — skills, global and state commands (DEV-209, 211, 216, 222).
- `agtoosa/cli/spec_cmd.py` — ``agtoosa spec new|quick|approve|amend`` (DEV-227).
- `agtoosa/cli/synthesize_cmd.py` — CLI command handler for agtoosa synthesize (DEV-039 / Stage 39).
- `agtoosa/cli/tooling_cmds.py` — keep-awake, sandbox, stack, arch-map, typecheck, addons, parity and integrity commands.
- `agtoosa/cli/verify_cmd.py` — ``agtoosa verify [gate...]`` (DEV-232): the numbered gate suite.

## agtoosa/core

- `agtoosa/core/agent_rules.py` — Universal AI Agent Workflow Enforcement & Instruction Injector (DEV-058).
- `agtoosa/core/citations.py` — Citations for context packs (DEV-255): where an item came from, why it is there, is it stale.
- `agtoosa/core/context_compiler.py` — Context Compiler v2: High-signal, token-efficient graph prompt packs for AI coding agents.
- `agtoosa/core/context_selection.py` — Shared context selection for every pack (DEV-286). Pure functions: callers read the graph and pass data in.
- `agtoosa/core/criteria.py` — Read acceptance criteria consistently, retaining line numbers for the graph.
- `agtoosa/core/evidence.py` — Evidence decision core (DEV-217): four-state evidence, obligations and guarded completion.
- `agtoosa/core/findings.py` — Normalized findings, coverage receipts, SARIF 2.1.0 and the exit-code contract (DEV-244, DEV-245).
- `agtoosa/core/install_source.py` — How this copy of Agtoosa was installed, and the command that reinstalls it (DEV-346).
- `agtoosa/core/lifecycle.py` — Lifecycle State Machine: Review validation and mathematical proof verification.
- `agtoosa/core/local_process.py` — Process helpers that behave the same on Windows, macOS and Linux (DEV-325).
- `agtoosa/core/model.py` — Core domain models for AgToosa Knowledge Graph.
- `agtoosa/core/pii.py` — PII redaction patterns that extend secret redaction (DEV-247).
- `agtoosa/core/ranking.py` — One PageRank for every caller (DEV-286). Pure function: callers read the graph and pass ids and edges in.
- `agtoosa/core/safe_write.py` — Safe, undoable file writes for commands that write files (DEV-190).
- `agtoosa/core/schema_check.py` — One stdlib JSON-schema checker for every file format Agtoosa publishes (DEV-335).
- `agtoosa/core/security.py` — Zero-trust security engine: secret redaction, path traversal guards, and gitignore enforcement.
- `agtoosa/core/story_ids.py` — Story ids: ``DEV-12``, or ``DEV-005a`` when a story was split into lettered parts (DEV-379).
- `agtoosa/core/submodular.py` — Information-theoretic submodular context optimization for AI coding agents.
- `agtoosa/core/topology_compiler.py` — Universal Multi-Host Agent Skill & Token-Budgeted Topology Traversal (DEV-037).
- `agtoosa/core/untrusted.py` — Handling of hostile text from pull requests (DEV-246).
- `agtoosa/core/versioning.py` — Release version numbers: read the forms people type, order them and work out the next one (DEV-343).

## agtoosa/federation

- `agtoosa/federation/manager.py` — Federation Manager: orchestrates multi-repository registration, syncing, and graph federation.
- `agtoosa/federation/resolver.py` — Cross-repository contract linker: connects consumer code calls to federated endpoints.
- `agtoosa/federation/schema_parser.py` — Contract Schema Parser: Extracts REST, gRPC, and GraphQL contracts into graph entities.
- `agtoosa/federation/synthesis.py` — Autonomous Cross-Language Microservice Synthesis Engine.

## agtoosa/graph

- `agtoosa/graph/caller_metrics.py` — Caller evidence for editor symbol metrics.
- `agtoosa/graph/community.py` — First-party deterministic community detection using modularity optimization (DEV-048).
- `agtoosa/graph/curvature.py` — Discrete differential geometry and curvature engine for software architecture graphs.
- `agtoosa/graph/embeddings.py` — Zero-dependency hashed feature embedding engine and vector search for AgToosa.
- `agtoosa/graph/export.py` — Multi-format graph export: JSON, Obsidian Vault, GraphML, Cypher, and Graphviz DOT.
- `agtoosa/graph/metrics.py` — Graph intelligence, metrics, community detection, and architectural health scorecard.
- `agtoosa/graph/migration.py` — Backed-up migration that keeps manual records and user configuration (DEV-274 AC-5).
- `agtoosa/graph/page_cache.py` — Builds the Studio page in the background and keeps it until its sources change.
- `agtoosa/graph/project_graph.py` — Unified project knowledge graph: ingest decisions, plan items, PRs and runs, answer cited questions (DEV-278).
- `agtoosa/graph/query.py` — Graph investigation and traversal algorithms: explain, path, and impact.
- `agtoosa/graph/retrieval.py` — Separate retrieval variants and held-out scoring (DEV-273 AC-2).
- `agtoosa/graph/server.py` — Lightweight Interactive HTTP Server for Agtoosa Studio (Stage 23).
- `agtoosa/graph/slice_engine.py` — Feature & User Story Vertical Slice Extractor (DEV-071).
- `agtoosa/graph/spectral.py` — Spectral and algebraic graph theory engine for AgToosa.
- `agtoosa/graph/store.py` — Transactional SQLite graph store with FTS5 inverted search.
- `agtoosa/graph/trust_report.py` — Read-only, local graph evidence shared by all clients (DEV-381).
- `agtoosa/graph/visual_drift.py` — Visual-to-Code Architecture Drift Verification Engine (DEV-033).
- `agtoosa/graph/visualizer.py` — Interactive standalone architecture exploration visualizer — Agtoosa Studio C4 Command Center.
- `agtoosa/graph/wiki.py` — Living C4 Architecture Wiki & Robert C. Martin Metrics Engine (DEV-034).

## agtoosa/mcp

- `agtoosa/mcp/registry.py` — MCP tool catalogue, visibility policy and name-to-handler bindings.
- `agtoosa/mcp/results.py` — MCP tool outcomes that keep direct handle_tool_call callers string-compatible.
- `agtoosa/mcp/server.py` — Native Model Context Protocol (MCP) Server for AgToosa.

## agtoosa/mcp/tools

- `agtoosa/mcp/tools/analysis.py` — Graph mathematics, runtime evidence and performance measurement.
- `agtoosa/mcp/tools/architecture.py` — Architecture queries, diagrams and attestations.
- `agtoosa/mcp/tools/graph.py` — Graph search, impact and context compilation.
- `agtoosa/mcp/tools/review.py` — Review, repair and refactoring tools.
- `agtoosa/mcp/tools/workflow.py` — Story planning, verification and project investigation.
- `agtoosa/mcp/tools/workspace.py` — Workspace captions, federated repositories and service generation.

## agtoosa/mcp

- `agtoosa/mcp/transport.py` — JSON-RPC framing, MCP requests, subscriptions and stdio error isolation.

## agtoosa/observability

- `agtoosa/observability/causal.py` — Causal inference engine implementing Judea Pearl's do-calculus and Structural Causal Models (SCMs).
- `agtoosa/observability/ingester.py` — Runtime Observability & Telemetry Ingestion Engine (DEV-017 / Stage 17).
- `agtoosa/observability/traces.py` — Distributed OpenTelemetry Trace Ingestion & Dynamic Topology Engine (DEV-030).

## agtoosa/parser

- `agtoosa/parser/base.py` — Base parser interface for language extractors.
- `agtoosa/parser/capabilities.py` — Parser capability registry, dialect inventory, and standardized ParseResult (DEV-040).
- `agtoosa/parser/doc_parser.py` — Parser for Agtoosa specifications, ADRs, and lifecycle markdown artifacts.
- `agtoosa/parser/event_lineage.py` — Event Lineage and Message Queue extractors for AgToosa.
- `agtoosa/parser/frameworks.py` — Framework Semantic Extractors (DEV-025 / Stage 25).
- `agtoosa/parser/grammar_adapters.py` — Optional tree-sitter grammar adapters (DEV-065).
- `agtoosa/parser/js_ts_parser.py` — Lightweight AST extractor for JavaScript and TypeScript files.

## agtoosa/parser/multimodal

- `agtoosa/parser/multimodal/derived.py` — Provenance and content-hash caching for derived content (OCR, transcription) (DEV-274 AC-2).
- `agtoosa/parser/multimodal/diagram_parser.py` — Zero-dependency visual architecture diagram parser for Mermaid, PlantUML, and Excalidraw (DEV-033).
- `agtoosa/parser/multimodal/doc_ingester.py` — Multimodal document and web ingester (DEV-033).
- `agtoosa/parser/multimodal/office_reader.py` — Content-bearing readers with source-bound citations (DEV-067).
- `agtoosa/parser/multimodal/optional_adapters.py` — Optional content adapters (PDF, image OCR, audio) with truthful availability (DEV-067).
- `agtoosa/parser/multimodal/url_fetch.py` — Validated URL fetching that keeps fetched bodies apart from URL metadata (DEV-274 AC-3).

## agtoosa/parser

- `agtoosa/parser/polyglot_parser.py` — Polyglot parser extracting symbols, structs, functions, and imports across multiple programming languages.
- `agtoosa/parser/project_records.py` — Pure extraction of project records for the unified project graph (DEV-278).
- `agtoosa/parser/python_parser.py` — AST extractor for Python source files using standard library ast.
- `agtoosa/parser/rationale.py` — Source rationale and decision provenance extractor (DEV-047).
- `agtoosa/parser/resolver.py` — Scoped symbol resolution and candidate set disambiguation (DEV-041).
- `agtoosa/parser/scanner.py` — File scanner with configurable exclusions, security sandboxing, and safety filters.
- `agtoosa/parser/shell_parser.py` — Lightweight AST extractor for Shell and Bash scripts.
- `agtoosa/parser/swift_linker.py` — Turn recorded Swift calls into edges, only when exactly one target is possible (DEV-301).
- `agtoosa/parser/swift_parser.py` — Swift extraction via tree-sitter (DEV-301).

## agtoosa/refactor

- `agtoosa/refactor/dead_code.py` — Dead Code & Zombie Symbol Pruning Engine (DEV-020 / Stage 20).
- `agtoosa/refactor/decoupler.py` — Automated Cycle Decoupling Engine (DEV-019 / Stage 19).
- `agtoosa/refactor/engine.py` — Autonomous AST Patch Engine (DEV-022 / Stage 22).
- `agtoosa/refactor/prune.py` — Prune dead code: rescan, delete, run the project's tests, and put back only what they need (DEV-312).

## agtoosa/repair

- `agtoosa/repair/agent.py` — Autonomous PR Repair & Code Review Agent Engine (DEV-031).

## agtoosa/review

- `agtoosa/review/ci.py` — CI/CD Quality Gate: Automated GitHub PR comment generation and architectural invariant enforcement.
- `agtoosa/review/freshness.py` — Whether the knowledge graph still describes the code on disk.
- `agtoosa/review/guard.py` — Architectural Guard and Drift Linter Engine (DEV-024 / Stage 24).
- `agtoosa/review/intelligence.py` — Review Intelligence: Architecture drift alarms, layer boundary enforcement, and PR diff analysis.
- `agtoosa/review/memory.py` — Architectural Memory Bank: Storing team decisions, architectural lessons, and design rules.
- `agtoosa/review/module_graph.py` — File-to-file import dependencies, resolved by module path.
- `agtoosa/review/monorepo.py` — Monorepo Package Boundary Enforcement Engine (DEV-016 / Stage 16).
- `agtoosa/review/pr_bot.py` — PR Blast Radius & Breaking Schema Review Bot (DEV-029).
- `agtoosa/review/socratic_audit.py` — Socratic Architecture Audit & 1-Click God-Node Refactoring Blueprints (DEV-036).

## agtoosa/security

- `agtoosa/security/approvals.py` — Tamper-resistant approval gates (DEV-243): an agent cannot approve its own work.
- `agtoosa/security/attestation.py` — Zero-Knowledge Architecture Cryptographic Attestation Engine.
- `agtoosa/security/maintenance.py` — Protect framework files with a maintenance mode (DEV-185).
- `agtoosa/security/policy.py` — Policy-as-code (DEV-237): one repo-local contract for what agents may touch, run, reach and approve.
- `agtoosa/security/safe_git.py` — Safe cloning of repositories we do not own: URL allow rules and a git invocation that runs nothing.

## agtoosa/semantic

- `agtoosa/semantic/gateway.py` — Zero-trust semantic provider gateway, egress boundary, and prompt cache (DEV-049).
- `agtoosa/semantic/guard.py` — Zero-Trust Multi-Agent Semantic Extraction & Hallucination Guard (DEV-035).

## agtoosa/watcher

- `agtoosa/watcher/hooks.py` — Git hook installer and manager for automated continuous graph integrity.
- `agtoosa/watcher/watcher.py` — Filesystem watcher for continuous incremental knowledge graph indexing.

## agtoosa/workflow

- `agtoosa/workflow/adapters.py` — Platform adapters with compatibility tiers and conformance scenarios (DEV-233).
- `agtoosa/workflow/agent_adapters.py` — Adapter contract for dispatched agent runs (DEV-281).
- `agtoosa/workflow/agent_memory.py` — Agent identity layers and memory curation (DEV-252).
- `agtoosa/workflow/agent_routing.py` — Local-first agent selection and shared dispatch budgets (DEV-385).
- `agtoosa/workflow/answer_surface.py` — One investigation pipeline and one render contract for every surface (DEV-273 AC-4).
- `agtoosa/workflow/auto_refresh.py` — Bring the knowledge graph up to date before a read command answers (DEV-287).
- `agtoosa/workflow/autonomy.py` — Local operator policy and transactional run state. Never read checkout settings.
- `agtoosa/workflow/autopilot.py` — Whether Agtoosa may act on ordinary requests in a project, and what the project still lacks (DEV-410).
- `agtoosa/workflow/baseline.py` — Frozen baseline, drift impact and adaptive rigor suggestion (DEV-239). Offline and deterministic.
- `agtoosa/workflow/build_loop.py` — Build one thin slice at a time, and capture small tasks without a spec (DEV-228).
- `agtoosa/workflow/capability_ledger.py` — Capability and evidence ledger (DEV-069).
- `agtoosa/workflow/capsule_export.py` — Render a handoff capsule for the agent that will do the work (DEV-336). The JSON capsule stays the only format.
- `agtoosa/workflow/case_repair.py` — Plan tracked path casing fixes without relying on the filesystem's case rules.
- `agtoosa/workflow/change_base.py` — Find the commit a branch started from, and download it when this clone does not have it (DEV-317).
- `agtoosa/workflow/change_risk.py` — How much care one change needs: Quick, Standard, Advanced or Critical (DEV-411).
- `agtoosa/workflow/checkpoints.py` — Human verification checkpoints at the end of a build phase (DEV-261).
- `agtoosa/workflow/command_log.py` — One structured line per command run, so a failed run stays visible in ``agtoosa doctor`` (DEV-334).
- `agtoosa/workflow/compliance.py` — Security validation at every stage with a compliance report (DEV-208).
- `agtoosa/workflow/constitution.py` — Project constitution checked by every spec and plan (DEV-213).
- `agtoosa/workflow/context_evidence.py` — Context explain, coverage diagnostics and the pack-versus-plain-search rubric (DEV-255).
- `agtoosa/workflow/criteria_conversion.py` — Build scoped edits without modifying evidence or executing project code.
- `agtoosa/workflow/cross_review.py` — Second-model review: a redacted prompt to hand to another model, and its answer as evidence (DEV-334).
- `agtoosa/workflow/debug_qa.py` — Guided debugging and AC-mapped QA (DEV-229).
- `agtoosa/workflow/decision_step.py` — Decision-focused next step: one decision, at most two options, one recommendation (DEV-219).
- `agtoosa/workflow/delivery_verdict.py` — Offline delivery gate for one snapshot of runner and reviewer evidence.
- `agtoosa/workflow/deps.py` — Dependency freshness and vulnerability check across registries (DEV-206).
- `agtoosa/workflow/devtools.py` — Small framework tools: keep-awake, isolated test home, stack checks, architecture map, type-check hook,
- `agtoosa/workflow/dispatch.py` — Dispatch an approved spec as bounded agent runs (DEV-281).
- `agtoosa/workflow/dispatch_recovery.py` — Tell a dead dispatch from a live one and clean up after the dead one (DEV-294).
- `agtoosa/workflow/doctor.py` — ``agtoosa doctor`` (DEV-253): one health check for install, hooks, graph, adapters and state.
- `agtoosa/workflow/dogfood.py` — Dogfood tracks: work on Agtoosa's own engine, or build its next product specs.
- `agtoosa/workflow/drift_providers.py` — Ways to measure drift since the frozen baseline (DEV-336). Built in only; nothing is loaded from outside the package.
- `agtoosa/workflow/economics.py` — Cache-aware session economics from local transcripts (DEV-248).
- `agtoosa/workflow/edit_guard.py` — Guard rails around agent edits (DEV-282): a preview before, a strict check after.
- `agtoosa/workflow/evidence_cohort.py` — Frozen cohort, raw-sample measurement and release evidence ledger (DEV-275).
- `agtoosa/workflow/evidence_logs.py` — Log and CI failure evidence: template mining, frame linking and keyword search (DEV-254). Stdlib only, deterministic.
- `agtoosa/workflow/experience.py` — Adaptive experience level: how much explanation a reply carries (DEV-221). Local counts only.
- `agtoosa/workflow/global_install.py` — User-global install and AI CLI detection (DEV-216, DEV-224). The home directory is a parameter, never assumed.
- `agtoosa/workflow/handoff.py` — Handoff capsules and the result import gate (DEV-235).
- `agtoosa/workflow/hook_guard.py` — Agent-host hook guard (DEV-200): enforce rules before a tool runs instead of asking in prose.
- `agtoosa/workflow/hook_repair.py` — Classify legacy settings by identity, never by executing workspace scripts.
- `agtoosa/workflow/hybrid_agents.py` — Policy-gated, patch-only agent adapters. Provider configuration is operator-owned.
- `agtoosa/workflow/ideas.py` — Ideas kept for later, apart from committed work (DEV-417).
- `agtoosa/workflow/instruction_audit.py` — Read-only audit of the instruction files agents load (DEV-304).
- `agtoosa/workflow/intake.py` — Project intake: context files, goal contracts and readiness gates (DEV-226).
- `agtoosa/workflow/intent.py` — What an ordinary request asks for, and what it allows (DEV-409).
- `agtoosa/workflow/interchange.py` — Cross-framework interchange with Spec Kit, OpenSpec, BMAD and Kiro, with an explicit loss report (DEV-240).
- `agtoosa/workflow/investigation.py` — Cited investigation answers with visible uncertainty (DEV-068).
- `agtoosa/workflow/issue_sync.py` — Keep GitHub issues matching the Master-Plan (DEV-303, /ag-sync).
- `agtoosa/workflow/lane_gate.py` — Checks that every parallel result passes, and the merge of lanes that a person or host built (DEV-340).
- `agtoosa/workflow/launch_readiness.py` — Project launch checklist behind ``agtoosa ship all --readiness`` (DEV-334).
- `agtoosa/workflow/lean_budget.py` — Lean token budget: a light first start and a lean context per slice (DEV-181). Token counts are estimates (chars / 4).
- `agtoosa/workflow/legacy_migrate.py` — Move a project scaffolded by AgToosa-legacy onto AgToosa (DEV-242).
- `agtoosa/workflow/live_status.py` — Zero-token live status for agent runs (DEV-250).
- `agtoosa/workflow/maintainer.py` — Scheduled maintainer routine: multi-repo review with a circuit breaker and cross-run memory (DEV-251).
- `agtoosa/workflow/next_router.py` — One-phase lifecycle router behind ``agtoosa next`` (DEV-225).
- `agtoosa/workflow/offboard.py` — Take a whole Agtoosa setup back out of a project (DEV-344).
- `agtoosa/workflow/official_packs.py` — The five official packs. Plain markdown skills; no code is installed.
- `agtoosa/workflow/old_plan.py` — Read open work from a Master-Plan in the pre-graph AgToosa layout (v0.3.x).
- `agtoosa/workflow/onboard.py` — One-command onboarding for a new or existing repository (0.0.3).
- `agtoosa/workflow/other_copies.py` — Name the other AgToosa copies on a machine, without changing any of them (DEV-300).
- `agtoosa/workflow/output_binding.py` — Snapshot-bound outputs and targeted refresh (DEV-273 AC-3).
- `agtoosa/workflow/overrides.py` — Proposes, you approve: logged overrides of security and architecture concerns (DEV-223).
- `agtoosa/workflow/plan_advice.py` — Plan copilot: deterministic risk, optimization and insight suggestions with accept or ignore (DEV-205). No model, never edits the plan.
- `agtoosa/workflow/plan_forecast.py` — Seeded finish forecast from past estimate-to-actual ratios (DEV-288 AC-4, AC-5).
- `agtoosa/workflow/plan_health.py` — Plan health, readiness and a local dashboard (DEV-241).
- `agtoosa/workflow/plan_io.py` — Plan import and export with dry run, loss report and undo (DEV-257). Dependency-free: Excel is not read.
- `agtoosa/workflow/plan_merge.py` — Merge the Master-Plan and the changelog without conflicts between parallel stories (DEV-353).
- `agtoosa/workflow/plan_overview.py` — The Master-Plan at a glance, with what the project graph knows about each story (DEV-310).
- `agtoosa/workflow/plan_report.py` — Status report from the plan and git history, no model (DEV-256).
- `agtoosa/workflow/plan_rules.py` — Opt-in rules on plan events: a fixed set of triggers and actions, never shell (DEV-260).
- `agtoosa/workflow/plan_sync.py` — Maintain the plan from the specs and the Master-Plan (DEV-288 AC-1).
- `agtoosa/workflow/planning.py` — Plan model: dependencies, scheduling, capacity, views, estimates, what-if (DEV-202, 203, 204, 258, 259).
- `agtoosa/workflow/product_truth.py` — Claims about the product, each tied to the code it was checked against (DEV-336).
- `agtoosa/workflow/project_layout.py` — Problems in an existing project's files that would make Agtoosa misread it (DEV-379). Read-only.
- `agtoosa/workflow/project_manager.py` — Agentic project manager: keep the plan true from git, PR and CI events (DEV-280).
- `agtoosa/workflow/project_state.py` — One shared project snapshot for the CLI, MCP and Studio (DEV-289).
- `agtoosa/workflow/proof_graph.py` — Rebuild the proof graph of a story and compare every hash in it with the files now (DEV-336).
- `agtoosa/workflow/proof_regions.py` — Test code of a Rust or Swift file, found from the text alone (DEV-342).
- `agtoosa/workflow/receipts.py` — Coverage receipts (DEV-245): requested scope, analyzed set and what was not examined.
- `agtoosa/workflow/registry.py` — Registry, catalog and verified install of packs (DEV-234). Offline by default.
- `agtoosa/workflow/related_tests.py` — Choose the single tests a change can break, from the project graph (DEV-401).
- `agtoosa/workflow/release_plan.py` — Tie the Master-Plan to release versions (DEV-343).
- `agtoosa/workflow/release_transaction.py` — Recoverable multi-file publication for story and version shipping.
- `agtoosa/workflow/repo_upkeep.py` — GitHub upkeep for one repository: labels, settings and merged branches (DEV-338).
- `agtoosa/workflow/request_checkpoint.py` — Where the last verified step of a request ended, kept locally so another session can go on (DEV-416).
- `agtoosa/workflow/request_flow.py` — The next bounded action for one request, from intent to a reconciled result (DEV-412).
- `agtoosa/workflow/revert.py` — Logical-unit revert (DEV-231): undo a story, a phase or a task, not a commit hash.
- `agtoosa/workflow/review_record.py` — The last architecture review: what it found, what it looked at and whether that is still the current code.
- `agtoosa/workflow/roles.py` — Role agents and per-job model routing (DEV-182). Tiers are fixed; model names come from the project's config.
- `agtoosa/workflow/routed_dispatch.py` — Bind local dispatch configuration to one shared router and isolated attempts (DEV-387).
- `agtoosa/workflow/run_metrics.py` — Local task measurements: duration, model tokens, changed files and pack hit share (DEV-289).
- `agtoosa/workflow/run_queue.py` — Usage-limit-aware run queue for unattended agent work (DEV-249).
- `agtoosa/workflow/run_view.py` — What Studio shows about agent runs (DEV-297): a read-only model over the dispatcher's local files.
- `agtoosa/workflow/sbom.py` — CycloneDX software bill of materials from manifests and lockfiles (DEV-247).
- `agtoosa/workflow/scaffold.py` — Architecture-first scaffolding and pattern validation (DEV-210). Python import direction only.
- `agtoosa/workflow/scan.py` — ``agtoosa scan``: read-only graph and report for a repository Agtoosa will not modify (DEV-283).
- `agtoosa/workflow/scan_diff.py` — Baseline comparison between two scan reports (DEV-285).
- `agtoosa/workflow/scan_export.py` — Shareable static report from a scan (DEV-285): one self-contained HTML or Markdown file.
- `agtoosa/workflow/scan_fleet.py` — Scan many repositories together, and rescan them on a schedule (DEV-285).
- `agtoosa/workflow/scan_report.py` — Report for ``agtoosa scan`` (DEV-283): findings over graph data, each with citations.
- `agtoosa/workflow/scenario_run.py` — Run the scenario corpus against a workspace and keep a report (DEV-336).
- `agtoosa/workflow/self_update.py` — ``agtoosa update``: install the newest GitHub release after checking its SHA-256 (DEV-337).
- `agtoosa/workflow/session_handoff.py` — Local session handoff for clearing AI chat context between coding sessions.
- `agtoosa/workflow/setup_transactions.py` — Every ``agtoosa setup`` run can be taken back, byte for byte (DEV-337).
- `agtoosa/workflow/ship_followup.py` — What is left after shipping: failed checks, an unpublished version, an old Homebrew formula (DEV-431).
- `agtoosa/workflow/ship_phase.py` — Ship phase (DEV-230): readiness, changelog, archive, plan update and retrospective.
- `agtoosa/workflow/skill_library.py` — Engineering skill library and stack detection that selects matching skills (DEV-211, DEV-209). Offline, markdown only.
- `agtoosa/workflow/skill_router.py` — Deterministic skill routing with priorities, fallback and catalog governance (DEV-214).
- `agtoosa/workflow/spec_authoring.py` — Spec authoring: new, quick, approve, amend (DEV-227).
- `agtoosa/workflow/spec_context.py` — Linked code for a new spec, and specs started from a scan suggestion (DEV-305).
- `agtoosa/workflow/spec_drift.py` — Spec-to-code drift gate: code needs an approved owner spec, approved criteria need proof (DEV-279).
- `agtoosa/workflow/spec_model.py` — Read a spec file into data: acceptance criteria, tasks, work packages and verify commands.
- `agtoosa/workflow/spec_quality.py` — Spec quality gates: clarify, requirements checklist and cross-artifact analysis (DEV-215).
- `agtoosa/workflow/stale_evidence.py` — Stale-evidence tracking: a recorded result is stale when any input it depended on changed (DEV-218).
- `agtoosa/workflow/start.py` — Calm conversational start (DEV-180): say hi, pick a project, then work. One question at a time, at most two next steps (see docs/voice.md).
- `agtoosa/workflow/state_location.py` — Out-of-repo mode: keep .agtoosa outside the code folder, behind a symlink (DEV-222).
- `agtoosa/workflow/structure_rules.py` — Configurable code-structure guardrails with enforcement levels (DEV-207).
- `agtoosa/workflow/studio_data.py` — Read models and the two actions behind Studio's Home, Specs, Plan and Agents screens (DEV-291).
- `agtoosa/workflow/testing_scope.py` — Right-sized testing: tests only when needed or asked (DEV-184).
- `agtoosa/workflow/tracker.py` — Tracker mirror: neutral export, GitHub issue payloads, idempotent sync plan and proposal-only import (DEV-238).
- `agtoosa/workflow/uninstall.py` — ``agtoosa uninstall``: the project by default; the home folder and the tool only when asked (DEV-407).
- `agtoosa/workflow/update_project.py` — Preflight a single workspace and hand its exact plan to the installed tool.
- `agtoosa/workflow/verified_actions.py` — Verified-action contracts for check and repair suggestions (DEV-273 AC-5).
- `agtoosa/workflow/verified_loop.py` — Opt-in queue runner. Only trusted operator tooling can attest or publish.
- `agtoosa/workflow/verify.py` — Deterministic verifier gates (DEV-232): a numbered suite with stable exit codes.
- `agtoosa/workflow/work_order.py` — One work order for the next task, assembled from the existing engines (DEV-289, AC-1).
- `agtoosa/workflow/work_packages.py` — Work-package DAG, ownership checks and worktree lanes with sequential fallback (DEV-236).
- `agtoosa/workflow/workflow_skills.py` — Workflows as on-demand skills (DEV-201).
- `agtoosa/workflow/workspace.py` — Multi-project workspace: adopt apps and propagate updates (DEV-188). The home directory is a parameter.
