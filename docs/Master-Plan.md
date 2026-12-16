# Agtoosa2 — Master Plan

> **Source of truth for Agtoosa Revision 2 development.**  
> **Architecture:** Unified Graph-Native Engineering Operating System.  
> **Historical Archive:** See [docs/archive/Master-Plan-Archive.md](archive/Master-Plan-Archive.md) for full historical specifications of completed Milestones 1–14, 17, and EPIC-001.

## Project Charter

| Field | Value |
|---|---|
| Product | `Agtoosa2` |
| Repository | `https://github.com/sky2464/Agtoosa` |
| Version | `0.9.11` (Active Frontier) |
| Core Engine | Python 3.11+ (SQLite FTS5, Zero-Dependency Standard Library) |
| Active Milestone | `v0.9.5` — **Milestone 18 (DEV-052–DEV-055) Delivered & Shipped (100% Complete)** |
| Foundation Gate | [**EPIC-001 — Trusted Knowledge Intelligence**](specs/epic-001-trusted-knowledge-intelligence.md) (DEV-040–049) — implementation recorded; all-language acceptance gaps reopened by the [2026-09-30 review](research/2026-09-30-parity-revalidation.md) |
| Delivered Milestones | Milestone 1–12, 14, 15, 17, 18 & EPIC-001 (All 55 Stages Delivered & Verified) |

## Next Development Epic: Milestone 21 — Measured Parity and Complete Knowledge Coverage

**Future specification:** [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md). **Research:** [2026-09-30 parity revalidation](research/2026-09-30-parity-revalidation.md). **Status:** Planned; acceptance evidence pending. Existing release/stage labels above are historical development records, not evidence of all-language Graphify parity.

The latest source review and temporary probes show that the current evaluator assigns a precision constant over three fixture families, most non-Python parsers remain limited regex implementations, failed extraction can replace valid indexed symbols, and multimodal ingestion does not yet provide all advertised content formats. Preserve DEV-033–063 and the ongoing Studio work; close these acceptance gaps before broader intelligence claims.

| Order | Story | Future development | Acceptance dependency |
|---|---|---|---|
| 1 | **DEV-064** | Real node/typed-edge precision and recall, all-current-language gold corpus, honest gate accounting | First; replaces full-scope claims based on the smoke evaluator |
| 2 | **DEV-065** | Optional grammar-backed adapters, scoped resolution and actual capability reporting | DEV-064 evaluation contract |
| 2 | **DEV-066** | Atomic index-run publication, invalidation, incremental equivalence and manual-record preservation | DEV-064; DEV-065 parser envelopes |
| 3 | **DEV-067** | General document content, then optional PDF/Office/image/audio/video adapters with citations | DEV-064–066 acceptance |
| 4 | **DEV-068** | Cited investigation, contradictions, current wiki/context and shared interface semantics | DEV-067 |
| 5 | **DEV-069** | Pinned paired Graphify evaluation, verified-action regression checks and release evidence ledger | DEV-064–068 |

Release numbering follows acceptance. Accuracy before breadth, all current languages, offline code indexing, optional configured cloud enrichment and first-party ownership remain the governing decisions.

---

## Next Development Queue (reconciled 2026-12-15)

Source of truth for **what to build next**. `agtoosa next` (DEV-225) reads this table. The same queue lives in tracker epic [#88](https://github.com/sky2464/Agtoosa/issues/88). New stories start at DEV-225; legacy ids DEV-159 to DEV-224 come from issues transferred from AgToosa-legacy and keep their tracker ids. Nothing is archived or pre-retired until the stories that carry its ideas ship.

**Track B (parallel, engine accuracy):** DEV-064 to DEV-069 from [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md), tracker [#87](https://github.com/sky2464/Agtoosa/issues/87). Umbrellas [#20](https://github.com/sky2464/Agtoosa/issues/20), [#23](https://github.com/sky2464/Agtoosa/issues/23), [#32](https://github.com/sky2464/Agtoosa/issues/32).

### Wave 1 — make AgToosa a complete workflow tool

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|
| 1 | DEV-220 | Resolve defects Ag2sa reproduced in AgToosa and Agtoosa2 | [#76](https://github.com/sky2464/Agtoosa/issues/76) | tracker only (spec authored when picked) |
| 2 | DEV-200 | Rules enforced by hooks, not prose — one guard layer for Claude, Cursor and Codex | [#55](https://github.com/sky2464/Agtoosa/issues/55) | tracker only (spec authored when picked) |
| 3 | DEV-201 | Workflows as on-demand skills — shrink what loads up front | [#56](https://github.com/sky2464/Agtoosa/issues/56) | tracker only (spec authored when picked) |
| 4 | DEV-225 | `agtoosa next` — one-phase lifecycle router over Master-Plan and specs | [#89](https://github.com/sky2464/Agtoosa/issues/89) | [spec](specs/spec-DEV-225-agtoosa-next-one-phase-lifecycle-router-over-master.md) |
| 5 | DEV-226 | `agtoosa init` and `goal` — project intake, context files and readiness gates | [#90](https://github.com/sky2464/Agtoosa/issues/90) | [spec](specs/spec-DEV-226-agtoosa-init-and-goal-project-intake-context-files.md) |
| 6 | DEV-227 | spec authoring flow — interview, goal contract, acceptance criteria, work packages and approval gate | [#91](https://github.com/sky2464/Agtoosa/issues/91) | [spec](specs/spec-DEV-227-spec-authoring-flow-interview-goal-contract-acceptance-criteria.md) |
| 7 | DEV-228 | `agtoosa build` and `task` — TDD slices, per-task commits and lightweight task capture | [#92](https://github.com/sky2464/Agtoosa/issues/92) | [spec](specs/spec-DEV-228-agtoosa-build-and-task-tdd-slices-per-task.md) |

### Wave 2 — finish the lifecycle, trust gates and core guards

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|
| 1 | DEV-243 | tamper-resistant approval gates — agents cannot approve themselves | [#107](https://github.com/sky2464/Agtoosa/issues/107) | [spec](specs/spec-DEV-243-tamper-resistant-approval-gates-agents-cannot-approve-themselves.md) |
| 2 | DEV-237 | policy-as-code — one repo-local boundary contract for paths, tools, network, secrets and approvals | [#101](https://github.com/sky2464/Agtoosa/issues/101) | [spec](specs/spec-DEV-237-policy-as-code-one-repo-local-boundary-contract.md) |
| 3 | DEV-255 | cited context packets — `context explain`, freshness and coverage diagnostics | [#119](https://github.com/sky2464/Agtoosa/issues/119) | [spec](specs/spec-DEV-255-cited-context-packets-context-explain-freshness-and-coverage.md) |
| 4 | DEV-217 | Evidence decision core — four-state evidence, obligations and guarded completion | [#73](https://github.com/sky2464/Agtoosa/issues/73) | tracker only (spec authored when picked) |
| 5 | DEV-232 | deterministic verifier gates, CI gate example and delivery evidence profiles | [#96](https://github.com/sky2464/Agtoosa/issues/96) | [spec](specs/spec-DEV-232-deterministic-verifier-gates-ci-gate-example-and-delivery.md) |
| 6 | DEV-230 | ship phase — release readiness, changelog, archive and retrospective | [#94](https://github.com/sky2464/Agtoosa/issues/94) | [spec](specs/spec-DEV-230-ship-phase-release-readiness-changelog-archive-and-retrospective.md) |
| 7 | DEV-233 | platform adapters with compatibility tiers and behavioural conformance scenarios | [#97](https://github.com/sky2464/Agtoosa/issues/97) | [spec](specs/spec-DEV-233-platform-adapters-with-compatibility-tiers-and-behavioural-conformance.md) |
| 8 | DEV-242 | legacy upgrade path — move projects scaffolded by AgToosa-legacy onto AgToosa | [#106](https://github.com/sky2464/Agtoosa/issues/106) | [spec](specs/spec-DEV-242-legacy-upgrade-path-move-projects-scaffolded-by-agtoosa.md) |
| 9 | DEV-229 | `agtoosa debug` and `qa` — six-phase diagnosis loop and AC-mapped QA runs | [#93](https://github.com/sky2464/Agtoosa/issues/93) | [spec](specs/spec-DEV-229-agtoosa-debug-and-qa-six-phase-diagnosis-loop.md) |
| 10 | DEV-231 | logical-unit revert — undo a story, phase or task, not a commit hash | [#95](https://github.com/sky2464/Agtoosa/issues/95) | [spec](specs/spec-DEV-231-logical-unit-revert-undo-a-story-phase-or.md) |
| 11 | DEV-241 | plan health, readiness and local dashboard | [#105](https://github.com/sky2464/Agtoosa/issues/105) | [spec](specs/spec-DEV-241-plan-health-readiness-and-local-dashboard.md) |
| 12 | DEV-253 | `agtoosa doctor` — one health check for install, hooks, graph, adapters and state | [#117](https://github.com/sky2464/Agtoosa/issues/117) | [spec](specs/spec-DEV-253-agtoosa-doctor-one-health-check-for-install-hooks.md) |
| 13 | DEV-244 | SARIF 2.1.0 output and a stable exit-code contract | [#108](https://github.com/sky2464/Agtoosa/issues/108) | [spec](specs/spec-DEV-244-sarif-2-1-0-output-and-a-stable.md) |
| 14 | DEV-245 | honest coverage receipts — say what was not examined; incomplete is not a pass | [#109](https://github.com/sky2464/Agtoosa/issues/109) | [spec](specs/spec-DEV-245-honest-coverage-receipts-say-what-was-not-examined.md) |
| 15 | DEV-206 | Enforced dependency freshness and vulnerability check across registries | [#62](https://github.com/sky2464/Agtoosa/issues/62) | tracker only (spec authored when picked) |
| 16 | DEV-208 | Security validation at every stage with a compliance report | [#64](https://github.com/sky2464/Agtoosa/issues/64) | tracker only (spec authored when picked) |
| 17 | DEV-207 | Configurable code-structure guardrails with enforcement levels | [#63](https://github.com/sky2464/Agtoosa/issues/63) | tracker only (spec authored when picked) |
| 18 | DEV-213 | Project constitution checked by every spec and plan | [#69](https://github.com/sky2464/Agtoosa/issues/69) | tracker only (spec authored when picked) |
| 19 | DEV-215 | Spec quality gates — clarify, requirements checklist and cross-artifact analysis | [#71](https://github.com/sky2464/Agtoosa/issues/71) | tracker only (spec authored when picked) |
| 20 | DEV-214 | Deterministic skill routing with priorities, fallback and catalog governance | [#70](https://github.com/sky2464/Agtoosa/issues/70) | tracker only (spec authored when picked) |
| 21 | DEV-184 | Right-Sized Testing — Tests Only When Needed or Asked | [#41](https://github.com/sky2464/Agtoosa/issues/41) | tracker only (spec authored when picked) |
| 22 | DEV-185 | Protect Framework Files — Maintenance Mode | [#42](https://github.com/sky2464/Agtoosa/issues/42) | tracker only (spec authored when picked) |
| 23 | DEV-190 | Safe Tool Use, Secrets Scan & Undo for File-Writing Commands | [#47](https://github.com/sky2464/Agtoosa/issues/47) | tracker only (spec authored when picked) |

### Wave 3 — operate and extend

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|
| 1 | DEV-180 | Calm Conversational Start — Say Hi, Pick a Project, Then Work | [#37](https://github.com/sky2464/Agtoosa/issues/37) | tracker only (spec authored when picked) |
| 2 | DEV-181 | Lean Token Budget — Light First Start & Lean Context per Slice | [#38](https://github.com/sky2464/Agtoosa/issues/38) | tracker only (spec authored when picked) |
| 3 | DEV-182 | Role Agents & Per-Job Model Routing | [#39](https://github.com/sky2464/Agtoosa/issues/39) | tracker only (spec authored when picked) |
| 4 | DEV-183 | Token & Cost Usage Reporting by Model | [#40](https://github.com/sky2464/Agtoosa/issues/40) | tracker only (spec authored when picked) |
| 5 | DEV-186 | Isolated Test Home for Dogfood Copies | [#43](https://github.com/sky2464/Agtoosa/issues/43) | tracker only (spec authored when picked) |
| 6 | DEV-187 | One-Click Updates with Migrations & Post-Update Health Check | [#44](https://github.com/sky2464/Agtoosa/issues/44) | tracker only (spec authored when picked) |
| 7 | DEV-188 | Multi-Project Workspace — Adopt Apps & Propagate Updates | [#45](https://github.com/sky2464/Agtoosa/issues/45) | tracker only (spec authored when picked) |
| 8 | DEV-189 | Plan Integrity Checks — One Truth, Nothing Drops, Can't Drift | [#46](https://github.com/sky2464/Agtoosa/issues/46) | tracker only (spec authored when picked) |
| 9 | DEV-191 | Connectors & Add-Ons Load Only When Needed | [#48](https://github.com/sky2464/Agtoosa/issues/48) | tracker only (spec authored when picked) |
| 10 | DEV-192 | Same Behaviour Across AI Tools (Codex, Cursor, Gemini) | [#49](https://github.com/sky2464/Agtoosa/issues/49) | tracker only (spec authored when picked) |
| 11 | DEV-193 | Stack-Aware Package Checks & Workspace Notes Placement | [#50](https://github.com/sky2464/Agtoosa/issues/50) | tracker only (spec authored when picked) |
| 12 | DEV-209 | Stack detection that generates matching skills | [#65](https://github.com/sky2464/Agtoosa/issues/65) | tracker only (spec authored when picked) |
| 13 | DEV-210 | Architecture-first scaffolding and pattern validation | [#66](https://github.com/sky2464/Agtoosa/issues/66) | tracker only (spec authored when picked) |
| 14 | DEV-211 | Engineering skill library from AiToosa and DevToosa | [#67](https://github.com/sky2464/Agtoosa/issues/67) | tracker only (spec authored when picked) |
| 15 | DEV-216 | User-global install — AgToosa available in every repo without per-repo files | [#72](https://github.com/sky2464/Agtoosa/issues/72) | tracker only (spec authored when picked) |
| 16 | DEV-218 | Stale-evidence tracking — reevaluate when inputs change | [#74](https://github.com/sky2464/Agtoosa/issues/74) | tracker only (spec authored when picked) |
| 17 | DEV-219 | Decision-focused next step | [#75](https://github.com/sky2464/Agtoosa/issues/75) | tracker only (spec authored when picked) |
| 18 | DEV-221 | Adaptive experience level | [#77](https://github.com/sky2464/Agtoosa/issues/77) | tracker only (spec authored when picked) |
| 19 | DEV-222 | Out-of-repo mode — keep AgToosa state outside the code folder | [#78](https://github.com/sky2464/Agtoosa/issues/78) | tracker only (spec authored when picked) |
| 20 | DEV-223 | Proposes, you approve — logged overrides of security and architecture concerns | [#79](https://github.com/sky2464/Agtoosa/issues/79) | tracker only (spec authored when picked) |
| 21 | DEV-224 | Detect installed AI CLIs and install only their adapters | [#80](https://github.com/sky2464/Agtoosa/issues/80) | tracker only (spec authored when picked) |
| 22 | DEV-170 | Distribution — PyPI, standalone binaries and extension marketplaces | [#27](https://github.com/sky2464/Agtoosa/issues/27) | tracker only (spec authored when picked) |
| 23 | DEV-234 | registry, catalog and official packs with verified install | [#98](https://github.com/sky2464/Agtoosa/issues/98) | [spec](specs/spec-DEV-234-registry-catalog-and-official-packs-with-verified-install.md) |
| 24 | DEV-235 | handoff capsules and result import gate | [#99](https://github.com/sky2464/Agtoosa/issues/99) | [spec](specs/spec-DEV-235-handoff-capsules-and-result-import-gate.md) |
| 25 | DEV-236 | parallel work packages, worktree lanes and project specialists | [#100](https://github.com/sky2464/Agtoosa/issues/100) | [spec](specs/spec-DEV-236-parallel-work-packages-worktree-lanes-and-project-specialists.md) |
| 26 | DEV-238 | tracker sync — GitHub Issues and Linear mirror with proposal-only import | [#102](https://github.com/sky2464/Agtoosa/issues/102) | [spec](specs/spec-DEV-238-tracker-sync-github-issues-and-linear-mirror-with.md) |
| 27 | DEV-239 | change-aware delivery — frozen baseline, drift impact and adaptive rigor | [#103](https://github.com/sky2464/Agtoosa/issues/103) | [spec](specs/spec-DEV-239-change-aware-delivery-frozen-baseline-drift-impact-and.md) |
| 28 | DEV-246 | untrusted-input safety for PR bot and repair — injection-safe rendering and fork isolation | [#110](https://github.com/sky2464/Agtoosa/issues/110) | [spec](specs/spec-DEV-246-untrusted-input-safety-for-pr-bot-and-repair.md) |
| 29 | DEV-247 | threat modeling, SBOM and PII redaction in the lifecycle | [#111](https://github.com/sky2464/Agtoosa/issues/111) | [spec](specs/spec-DEV-247-threat-modeling-sbom-and-pii-redaction-in-the.md) |
| 30 | DEV-248 | cache-aware session economics — measure cache reads vs writes and avoid chatter turns | [#112](https://github.com/sky2464/Agtoosa/issues/112) | [spec](specs/spec-DEV-248-cache-aware-session-economics-measure-cache-reads-vs.md) |
| 31 | DEV-252 | agent memory and identity layers with curation | [#116](https://github.com/sky2464/Agtoosa/issues/116) | [spec](specs/spec-DEV-252-agent-memory-and-identity-layers-with-curation.md) |

### Wave 4 — planning views and long tail

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|
| 1 | DEV-194 | Architecture Map Check for the Framework Itself | [#51](https://github.com/sky2464/Agtoosa/issues/51) | tracker only (spec authored when picked) |
| 2 | DEV-195 | Optional External Type-Safety Hook (JEV), Off by Default | [#52](https://github.com/sky2464/Agtoosa/issues/52) | tracker only (spec authored when picked) |
| 3 | DEV-196 | Keep-Awake Helper for Long Agent Runs | [#53](https://github.com/sky2464/Agtoosa/issues/53) | tracker only (spec authored when picked) |
| 4 | DEV-202 | Interactive plan views — board, list, timeline and portfolio over the Master-Plan | [#58](https://github.com/sky2464/Agtoosa/issues/58) | tracker only (spec authored when picked) |
| 5 | DEV-203 | Story dependencies with auto-scheduling and critical path | [#59](https://github.com/sky2464/Agtoosa/issues/59) | tracker only (spec authored when picked) |
| 6 | DEV-204 | Capacity planning — people, working days and load vs estimates | [#60](https://github.com/sky2464/Agtoosa/issues/60) | tracker only (spec authored when picked) |
| 7 | DEV-205 | AI plan copilot — risk, optimization and insight suggestions with accept/ignore | [#61](https://github.com/sky2464/Agtoosa/issues/61) | tracker only (spec authored when picked) |
| 8 | DEV-212 | Kiro platform adapter | [#68](https://github.com/sky2464/Agtoosa/issues/68) | tracker only (spec authored when picked) |
| 9 | DEV-240 | cross-framework interchange with Spec Kit, OpenSpec, BMAD and Kiro formats | [#104](https://github.com/sky2464/Agtoosa/issues/104) | [spec](specs/spec-DEV-240-cross-framework-interchange-with-spec-kit-openspec-bmad.md) |
| 10 | DEV-249 | usage-limit-aware run queue for unattended agent work | [#113](https://github.com/sky2464/Agtoosa/issues/113) | [spec](specs/spec-DEV-249-usage-limit-aware-run-queue-for-unattended-agent.md) |
| 11 | DEV-250 | zero-token live status for agent runs | [#114](https://github.com/sky2464/Agtoosa/issues/114) | [spec](specs/spec-DEV-250-zero-token-live-status-for-agent-runs.md) |
| 12 | DEV-251 | scheduled maintainer routine — multi-repo review with circuit breaker and cross-run memory | [#115](https://github.com/sky2464/Agtoosa/issues/115) | [spec](specs/spec-DEV-251-scheduled-maintainer-routine-multi-repo-review-with-circuit.md) |
| 13 | DEV-254 | log and failure evidence ingestion linked to the graph | [#118](https://github.com/sky2464/Agtoosa/issues/118) | [spec](specs/spec-DEV-254-log-and-failure-evidence-ingestion-linked-to-the.md) |

Already delivered and closed on 2026-12-15 as part of the Agtoosa2 to AgToosa swap: tracker issues #16, #17, #18, #19, #21, #22, #24, #25, #26, #28, #29, #30, #31, #33, #34, #35, #36 (DEV-001 to DEV-063 in this repo).

---

## Active Frontier: Milestone 15 (v0.9.0) — Delivered & Shipped

Milestone 15 establishes Agtoosa2 as an enterprise-grade trust and cross-service synthesis platform:

| Rank | Cycle ID | Title | Rating | Milestone | Status | Strategic Value & Architectural Impact |
|:---:|---|---|:---:|---|:---:|---|
| 🥇 | **DEV-038** | Zero-Knowledge Architecture Cryptographic Attestation | **70 / 100** | Milestone 15 (v0.9.0) | ✅ Done | **Cryptographic Security Proofs**: Produces cryptographically signed architectural attestations verifying compliance with layer boundary invariants without exposing proprietary source code. |
| 🥈 | **DEV-039** | Autonomous Cross-Language Microservice Synthesis | **68 / 100** | Milestone 15 (v0.9.0) | ✅ Done | **Multi-Language Generation**: Generates strongly-typed gRPC (.proto) and OpenAPI client/server adapters directly from federated multi-repo graph models. |

---

### DEV-038: Zero-Knowledge Architecture Cryptographic Attestation

- **Specification**: [docs/specs/spec-DEV-038-zero-knowledge-attestation.md](specs/spec-DEV-038-zero-knowledge-attestation.md)
- **Objective**: Allow teams and vendors to prove architectural compliance (layer boundary invariants, cyclic dependency freedom, dependency tier discipline) to auditors, clients, and CI quality gates without revealing proprietary symbol names, file paths, or source code.
- **Core Capabilities**:
  1. **Salted Blind Symbol Commitments**: Obfuscates symbol identities and file paths ($H(\text{symbol\_id} \parallel \text{salt})$) while binding them to verified architectural tiers (Tier 1 Entrypoint, Tier 2 Application/Engine, Tier 3 Domain Core).
  2. **Merkle Proof of Invariant Compliance**: Computes Merkle tree of compliant dependency edges ($T_a \to T_b$ where tier level $a \le b$) and guarantees zero circular dependencies (Tarjan cycle verification).
  3. **Cryptographically Signed Attestation Envelope**: Packages the Merkle root, tier statistics, blinded violation proofs (if any), and an HMAC-SHA256 signature into an attestation document (`.agtoosa/attestation.json`).
  4. **Zero-Knowledge Verification**: Third-party verifiers validate the digital signature, verify the Merkle root against known hashes, and verify invariant compliance without inspecting or accessing source code.
- **CLI & MCP Tooling**:
  - `agtoosa attest generate [--output <path>] [--key <secret>] [--json]`
  - `agtoosa attest verify <file> [--key <secret>] [--json]`
  - MCP Tools: `agtoosa_generate_attestation`, `agtoosa_verify_attestation`.

---

### DEV-039: Autonomous Cross-Language Microservice Synthesis

- **Specification**: [docs/specs/spec-DEV-039-microservice-synthesis.md](specs/spec-DEV-039-microservice-synthesis.md)
- **Objective**: Transform discovered knowledge graph endpoints, data schemas, and service contracts into strongly-typed gRPC services, OpenAPI specifications, and multi-language client/server boilerplate.
- **Core Capabilities**:
  1. **Graph Endpoint & Schema Extraction**: Gathers discovered API endpoints (`NodeType.FUNCTION` with `rest_endpoint` or `grpc_method`) and schema models (`NodeType.SCHEMA` / ORM models) from the knowledge graph and federated repos.
  2. **Protocol Buffers v3 Synthesis**: Generates clean, production-ready `.proto` definitions with message types, service RPC definitions, and standard options.
  3. **OpenAPI 3.0 / 3.1 Synthesis**: Generates valid OpenAPI definitions with JSON schema definitions, route specifications, response codes, and tags.
  4. **Multi-Language Client & Server Adapters**:
     - **Python**: FastAPI router boilerplate & `httpx` async client SDK.
     - **TypeScript**: Express router handler & typed `fetch` client SDK.
     - **Go**: `net/http` standard library server mux & HTTP client struct.
- **CLI & MCP Tooling**:
  - `agtoosa synthesize microservice [--service <name>] [--target python|typescript|go] [--format proto|openapi|code] [--output <dir>] [--json]`
  - MCP Tool: `agtoosa_synthesize_microservice`.

---

## Executive Summary: Delivered Cycles Archive

All previous milestones and foundation gates have been delivered, verified, and archived in [docs/archive/Master-Plan-Archive.md](archive/Master-Plan-Archive.md).

| Milestone | Cycles | Delivered Capabilities | Verification Fixtures | Archive Link |
|---|---|---|---|:---:|
| **Milestone 1 (v0.2.0-alpha)** | DEV-001, DEV-002 | AST Knowledge Graph Core, SQLite FTS5, Incremental Sync, Path & Impact Queries | `test_parser.py`, `test_store.py`, `test_query.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-1-knowledge-engine-core-v020-alpha) |
| **Milestone 2 (v0.2.0-beta)** | DEV-003, DEV-004 | Lifecycle Integration, Context Compilation (RAG), Native MCP Server | `test_lifecycle.py`, `test_mcp.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-2-lifecycle-integration--agent-context-v020-beta) |
| **Milestone 3 (v0.2.0-rc.2)** | DEV-005–DEV-008 | C4 Visualizer, Polyglot Parsers, Zero-Trust Security Sandbox, Streaming Scale | `test_visualizer.py`, `test_polyglot.py`, `test_security.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-3-production-hardening-scale--breadth-v020-rc2) |
| **Milestone 4 (v0.2.0-GA)** | DEV-009, DEV-010 | Continuous Watcher, Git Hooks, Review Intelligence, Architectural Memory Bank | `test_watcher.py`, `test_intelligence.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-4-operational-intelligence--automation-v020-ga) |
| **Milestone 5 (v0.2.x)** | DEV-011–DEV-014 | CI/CD PR Gate, Standalone Packaging, IDE Extension, Hybrid GraphRAG v2 | `test_ci_gate.py`, `test_extension.py`, `test_hybrid_rag.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-5-ecosystem-packaging--cicd-intelligence-v02x) |
| **Milestone 6 (v0.3.0)** | DEV-015, DEV-016 | Cross-Repo Federation, Contract Bindings, Monorepo Package Boundaries | `test_federation.py`, `test_monorepo.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-6-enterprise-federation--microservices-v030) |
| **Milestone 7 (v0.3.5)** | DEV-017, DEV-018 | OpenTelemetry Heatmap Overlay, Production Blast Radius | `test_telemetry.py`, `test_production_impact.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-7-runtime-observability--dynamic-heatmaps-v035) |
| **Milestone 8 (v0.4.0)** | DEV-019, DEV-020 | Autonomous Cycle Decoupling, Dead Code & Zombie Symbol Pruning | `test_decoupler.py`, `test_dead_code.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-8-autonomous-architecture-refactoring-engine-v040) |
| **Milestone 9 (v0.4.1)** | DEV-021–DEV-024 | Modular Studio Web, AST Patch Engine, Two-Way Studio Actions, Pre-Push Daemon | `test_studio_server.py`, `test_refactor_engine.py`, `test_guard.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-9-autonomous-code-actions--2-way-studio-sync-v041) |
| **Milestone 10 (v0.4.2)** | DEV-025, DEV-026 | Framework DI & Dynamic Routes, Async Message Queue & Event Bus Lineage | `test_framework_semantics.py`, `test_event_lineage.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-10-deep-polyglot-framework-semantics--distributed-event-lineage-v042) |
| **Milestone 11 (v0.5.0)** | DEV-027 | VS Code / Cursor In-Editor Gutter CodeLens & Marketplace Packaging | `test_extension.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-11-real-time-developer-surface--in-editor-codelens-v050) |
| **Milestone 12 (v0.6.0)** | DEV-028–DEV-032 | C4 Architecture-as-Code, PR Review Bot, Distributed Tracing, PR Repair, Benchmarking CI | `test_c4.py`, `test_pr_bot.py`, `test_distributed_traces.py`, `test_pr_repair.py`, `test_benchmark.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-12-cicd-pull-request-governance--deep-lineage-v060) |
| **Foundation Gate (EPIC-001)** | DEV-040–DEV-049 | Trusted Knowledge Intelligence, Scoped Identity, Parity Ledger, Semantic Gateway | `test_parser_capabilities.py`, `test_symbol_resolution.py`, `test_semantic_gateway.py` | [View Archive](archive/Master-Plan-Archive.md#foundation-gate-epic-001--trusted-knowledge-intelligence-dev-040049) |
| **Milestone 14 (v0.7.0)** | DEV-033–DEV-037 | Multimodal Ingestion, Living C4 Wiki, Zero-Trust Extraction, Socratic Audit, Universal Skill | `test_multimodal_drift.py`, `test_living_wiki.py`, `test_semantic_extraction.py`, `test_socratic_audit.py`, `test_universal_skill.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-14-multimodal-ingestion-living-c4-architecture-wiki--verified-knowledge-intelligence-v070--v080) |
| **Milestone 17 (DX-01)** | DEV-050 | Actionable Architecture Hints & Guided Next-Steps Engine | `test_metrics.py`, `spec-DEV-050-actionable-hints-and-guided-workflows.md` | [View Archive](archive/Master-Plan-Archive.md#developer-experience--guidance-milestone-17-dev-050) |
| **Milestone 17 (DX-02)** | DEV-051 | Human-Centric Dead-Code CLI Formatting & Progressive Dry-Run Preview | `test_dead_code.py`, `spec-DEV-051-dead-code-cli-ux.md` | [Spec](specs/spec-DEV-051-dead-code-cli-ux.md) |
| **Milestone 18 (v0.9.5)** | DEV-052 | Algebraic and Spectral Graph Theory Core | `test_spectral.py` | [Spec](specs/spec-DEV-052-algebraic-and-spectral-graph-theory.md) |
| **Milestone 18 (v0.9.5)** | DEV-053 | Information-Theoretic Submodular Context Optimization | `test_submodular.py`, `test_hybrid_rag.py` | [Spec](specs/spec-DEV-053-submodular-context-optimization.md) |
| **Milestone 18 (v0.9.5)** | DEV-054 | Discrete Differential Geometry and Forman-Ricci Curvature | `test_curvature.py`, `test_metrics.py` | [Spec](specs/spec-DEV-054-discrete-differential-geometry-and-curvature.md) |
| **Milestone 18 (v0.9.5)** | DEV-055 | Causal Architecture Inference and Pearl's Do-Calculus | `test_causal.py` | [Spec](specs/spec-DEV-055-causal-architecture-inference.md) |
| **Milestone 19 (v0.9.7)** | DEV-056 | Executive Studio Progressive Disclosure & Clean Command Center | `test_visualizer.py` | [Spec](specs/spec-DEV-056-executive-studio-progressive-disclosure.md) |
| **Milestone 19 (v0.9.7)** | DEV-057 | Enterprise Polyglot Noise Exclusion & Precision Scanning | `test_enterprise_scanner.py` | [Spec](specs/spec-DEV-057-enterprise-codebase-scanning-and-report-fidelity.md) |
| **Milestone 19 (v0.9.11)** | DEV-058 | Adaptive Onboarding, Genesis Dashboard & Agentic AI Workflow Enforcement | `test_agent_rules.py`, `test_genesis_onboarding.py` | [Spec](specs/spec-DEV-058-adaptive-onboarding-and-progressive-disclosure.md) |
| **Milestone 19 (v1.0.0)** | DEV-059 | Truthful Architecture Metrics, Dynamic Commit Deltas & Honest Governance | `test_metrics.py`, `test_genesis_onboarding.py` | [Spec](specs/spec-DEV-059-truthful-metrics-and-honest-governance.md) |
| **Milestone 19 (v0.9.10)** | DEV-060 | Zero-Friction Autopilot Governance (`autopilot` alias for `agent-init`) | `test_agent_rules.py`, `test_cli.py` | [Spec](specs/spec-DEV-060-zero-friction-autopilot-governance.md) |
| **Milestone 19 (v0.9.11)** | DEV-061 | Self-Update CLI & Cross-Platform Distribution (`update`/`upgrade`, `install.ps1` parity) | `test_cli.py`, `test_distribution.py` | [Spec](specs/spec-DEV-061-self-update-and-cross-platform-distribution.md) |
| **Milestone 20 (v1.1.0)** | DEV-062 | Interactive Scenario Playbooks & Step-by-Step Architecture Flow Stepper | `playbooks.js`, `network_view.js` | [Spec](specs/spec-DEV-062-interactive-scenario-playbooks.md) |
| **Milestone 20 (v1.1.0)** | DEV-063 | Strict 4-Tier Directional Pipeline Swimlane Layout | `swimlane_layout.js`, `network_view.js` | [Spec](specs/spec-DEV-063-horizontal-pipeline-swimlane-dag.md) |
| **Milestone 20 (v1.1.0)** | DEV-070 | Hierarchical Semantic Zoom & Subsystem Drilldown Engine | `lod_engine.js`, `network_view.js` | [Spec](specs/spec-DEV-070-hierarchical-semantic-zoom-and-drilldown.md) |
| **Milestone 20 (v1.1.0)** | DEV-071 | Feature & User Story Slice Lens | `store.py`, `visualizer.py`, `network_view.js` | [Spec](specs/spec-DEV-071-feature-story-slice-lens.md) |

---

## Active Frontier: Milestone 18 (v0.9.5) — Mathematical Foundations & Formal Invariants

| Rank | Cycle ID | Title | Rating | Milestone | Status | Strategic Value & Mathematical Foundation |
|:---:|---|---|:---:|---|:---:|---|
| 🥇 | **DEV-052** | Algebraic & Spectral Graph Theory Core | **95 / 100** | Milestone 18 (v0.9.5) | ✅ Done | **Spectral Invariants**: Graph Laplacian $\mathcal{L}$, Fiedler algebraic connectivity $\lambda_2$, Cheeger cut bounds, spectral radius $\lambda_1$, continuous resolvent shockwave blast radius, and Minimum Feedback Arc Set. |
| 🥈 | **DEV-053** | Submodular Context Optimization | **92 / 100** | Milestone 18 (v0.9.5) | ✅ Done | **Information Theory**: Budgeted maximum coverage knapsack solver guaranteeing a $(1 - 1/e) \approx 63.2\%$ approximation bound to optimal prompt compilation for LLM agents. |
| 🥉 | **DEV-054** | Discrete Differential Geometry & Curvature | **90 / 100** | Milestone 18 (v0.9.5) | ✅ Done | **Discrete Riemannian Geometry**: Forman-Ricci curvature $\mathbf{Ric}_F(e)$ detecting fragile hyperbolic choke points versus robust clusters; Gromov $\delta$-hyperbolicity. |
| 🎖️ | **DEV-055** | Causal Architecture Inference & Pearl's Do-Calculus | **88 / 100** | Milestone 18 (v0.9.5) | ✅ Done | **Causal Inference**: Structural Causal Models (SCM), Back-Door Criterion admissibility, and Average Causal Effect (ACE) separating causal failure cascades from confounding telemetry correlations. |

---

## Roadmap Graph

```mermaid
flowchart LR
    M1[M1-M12: Core, Federation, CI & Studio ✅] --> M14[M14: Multimodal, Living Wiki, Socratic Audit ✅]
    M1 --> EPIC1[EPIC-001: Trusted Knowledge Intelligence ✅]
    EPIC1 --> M14
    M14 --> M17[M17: Guided Workflows & CLI UX DEV-050, DEV-051 ✅]
    M14 --> M15[Milestone 15: Attestation & Synthesis DEV-038, DEV-039 ✅]
    M15 --> M18[Milestone 18: Mathematical Foundations DEV-052–DEV-055 ✅]
    M17 --> M18
    M18 --> M19[Milestone 19: Honest Governance DEV-056–DEV-059 ✅]
    M19 --> M20[Milestone 20: Playbooks & Flow Stepper DEV-062, DEV-063, DEV-070, DEV-071 ✅]
```

---

## Milestone 20 (v1.1.0) — Actionable Architecture Playbooks & Flow Visualization (Complete)

| Rank | Cycle ID | Title | Rating | Milestone | Status | Strategic Value & User Impact |
|:---:|---|---|:---:|---|:---:|---|
| 🥇 | **DEV-062** | Interactive Scenario Playbooks & Flow Stepper | **98 / 100** | Milestone 20 (v1.1.0) | ✅ Done | **Execution Storyboards**: Interactive stepper controls, narrative story card, focus attenuation, and animated energy packet pulses. |
| 🥈 | **DEV-063** | Strict 4-Tier Directional Pipeline Swimlane Layout | **96 / 100** | Milestone 20 (v1.1.0) | ✅ Done | **Horizontal Pipeline DAG**: Strict left-to-right 4-tier layout with cubic Bézier routing and overhead crimson layer inversion bypass curves. |
| 🥉 | **DEV-070** | Hierarchical Semantic Zoom & Subsystem Drilldown Engine | **95 / 100** | Milestone 20 (v1.1.0) | ✅ Done | **Progressive Disclosure**: 3 Levels of Detail (LOD 1, 2, 3), logarithmic conduit super-pipes, double-click subsystem framing, and breadcrumbs. |
| 🎖️ | **DEV-071** | Feature & User Story Slice Lens | **95 / 100** | Milestone 20 (v1.1.0) | ✅ Done | **Vertical Architecture Slicing**: Isolates Story ➔ Criteria ➔ Impl ➔ Tests ➔ Shared Kernel, reducing noise by >95% with 1-click Bounded Context Pack export. |

> **Numbering note (2026-12-15):** this repo took over the AgToosa name. New stories start at **DEV-225** so they never collide with the legacy Bash series (DEV-001..224). DEV-001..071 in this file are the former Agtoosa2 series.
