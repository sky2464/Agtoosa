# AgToosa — Master Plan

> **Source of truth for AgToosa development.**  
> **Architecture:** Unified Graph-Native Engineering Operating System.  
> **Historical Archive:** See [docs/archive/Master-Plan-Archive.md](archive/Master-Plan-Archive.md) for full historical specifications of completed Milestones 1–15, 17, 18, 20 and EPIC-001.

## Project Charter

| Field | Value |
|---|---|
| Product | `AgToosa` |
| Repository | `https://github.com/sky2464/Agtoosa` |
| Version | See [Releases](#releases) |
| Core Engine | Python 3.11+ (SQLite FTS5, Zero-Dependency Standard Library) |
| Open work | The next version in [Releases](#releases) and the [queue](#next-development-queue-reconciled-2026-12-15) |
| Foundation Gate | [**EPIC-001 — Trusted Knowledge Intelligence**](specs/epic-001-trusted-knowledge-intelligence.md) (DEV-040–049) — implementation recorded; all-language acceptance gaps reopened by the [2026-09-30 review](research/2026-09-30-parity-revalidation.md) |
| Delivered Milestones | Milestone 1–12, 14, 15, 17, 18 & EPIC-001 (All 55 Stages Delivered & Verified) |

## Closed Epic: Milestone 21 — Measured Parity and Complete Knowledge Coverage

**Specification:** [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md). **Research:** [2026-09-30 parity revalidation](research/2026-09-30-parity-revalidation.md). **Status:** Closed 2026-12-20; its last open box is the paired comparison runs, which the owner skipped, so no parity claim is made. Existing release/stage labels above are historical development records, not evidence of all-language ag-graph parity.

The 2026-09-30 review that opened this epic found that the evaluator assigned a precision constant over three fixture families, most non-Python parsers remain limited regex implementations, failed extraction can replace valid indexed symbols, and multimodal ingestion does not yet provide all advertised content formats. Preserve DEV-033–063 and the ongoing Studio work; close these acceptance gaps before broader intelligence claims.

| Order | Story | Future development | Acceptance dependency | Spec | Status |
|---|---|---|---|---|---|
| 1 | **DEV-064** | Real node/typed-edge precision and recall, all-current-language gold corpus, honest gate accounting | First; replaces full-scope claims based on the smoke evaluator | [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md) | Closed 2026-12-20 |
| 2 | **DEV-065** | Optional grammar-backed adapters, scoped resolution and actual capability reporting | DEV-064 evaluation contract | [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md) | Closed 2026-12-20 |
| 2 | **DEV-066** | Atomic index-run publication, invalidation, incremental equivalence and manual-record preservation | DEV-064; DEV-065 parser envelopes | [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md) | Closed 2026-12-20 |
| 3 | **DEV-067** | General document content, then optional PDF/Office/image/audio/video adapters with citations | DEV-064–066 acceptance | [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md) | Closed 2026-12-20 |
| 4 | **DEV-068** | Cited investigation, contradictions, current wiki/context and shared interface semantics | DEV-067 | [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md) | Closed 2026-12-20 |
| 5 | **DEV-069** | Pinned paired ag-graph evaluation, verified-action regression checks and release evidence ledger | DEV-064–068 | [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md) | Closed 2026-12-20 |

Release numbering follows acceptance. Accuracy before breadth, all current languages, offline code indexing, optional configured cloud enrichment and first-party ownership remain the governing decisions.

---

## Releases

`/ag ship` is an alias for `/ag-ship`. Both return after triggering automated publication unless `--wait` is requested. See [release follow-up](releasing.md).

Written by `agtoosa release` from the specs' target versions. The numbering rule is in [the constitution](constitution.md).

<!-- AGTOOSA_RELEASES_START -->
| Version | Status | Released on | Progress | Stories |
|---|---|---|---|---|
| 0.0.6 | Released | 2026-12-30 | — | — |
| 0.0.7 | Released | 2026-12-31 | 28 of 28 stories done | DEV-325, DEV-333, DEV-334, DEV-335, DEV-336, DEV-337, DEV-338, DEV-339, DEV-340, DEV-342, DEV-343, DEV-344, DEV-345, DEV-346, DEV-347, DEV-348, DEV-349, DEV-350, DEV-351, DEV-353, DEV-355, DEV-356, DEV-357, DEV-358, DEV-361, DEV-363, DEV-364, DEV-365 |
| 0.0.8 | Released | 2026-12-31 | 9 of 9 stories done | DEV-359, DEV-366, DEV-367, DEV-368, DEV-369, DEV-370, DEV-371, DEV-372, DEV-373 |
| 0.0.9 | Released | 2026-12-31 | 4 of 4 stories done | DEV-374, DEV-375, DEV-376, DEV-377 |
| 0.0.10 | Released | 2026-12-31 | 1 of 1 stories done | DEV-379 |
| 0.0.11 | Released | 2026-12-31 | 1 of 1 stories done | DEV-380 |
| 0.1.0 | Released | 2026-12-31 | 11 of 11 stories done | DEV-381, DEV-382, DEV-383, DEV-384, DEV-385, DEV-386, DEV-387, DEV-388, DEV-389, DEV-390, DEV-391 |
| 0.1.1 | Released | 2026-12-31 | 4 of 4 stories done | DEV-392, DEV-393, DEV-394, DEV-395 |
| 0.1.2 | Released | 2026-12-31 | 3 of 3 stories done | DEV-396, DEV-397, DEV-398 |
| 0.1.3 | Released | 2026-12-31 | 6 of 6 stories done | DEV-399, DEV-400, DEV-401, DEV-402, DEV-403, DEV-404 |
| 0.1.4 | Released | 2026-12-31 | 1 of 1 stories done | DEV-405 |
| 0.1.5 | Released | 2027-01-01 | 1 of 1 stories done | DEV-406 |
| 0.1.6 | Released | 2027-01-01 | 2 of 2 stories done | DEV-407, DEV-408 |
| 0.1.7 | Released | 2027-01-01 | 10 of 10 stories done | DEV-409, DEV-410, DEV-411, DEV-412, DEV-413, DEV-414, DEV-415, DEV-416, DEV-417, DEV-418 |
| 0.1.8 | Released | 2027-01-01 | 1 of 1 stories done | DEV-423 |
| 0.1.9 | Released | 2027-01-02 | 6 of 6 stories done | DEV-419, DEV-420, DEV-421, DEV-422, DEV-424, DEV-425 |
| 0.1.10 | Released | 2027-01-02 | 3 of 3 stories done | DEV-426, DEV-427, DEV-428 |
| 0.1.11 | Released | 2027-01-02 | 3 of 3 stories done | DEV-429, DEV-430, DEV-431 |
<!-- AGTOOSA_RELEASES_END -->

## Next Development Queue (reconciled 2026-12-15)

Source of truth for **what to build next**. `agtoosa next` (DEV-225) reads this table. The same queue lives in tracker epic [#88](https://github.com/sky2464/Agtoosa/issues/88). New stories start at DEV-225; legacy ids DEV-159 to DEV-224 come from issues transferred from AgToosa-legacy and keep their tracker ids. Nothing is archived or pre-retired until the stories that carry its ideas ship.

**Track B (parallel, engine accuracy):** DEV-064 to DEV-069 from [EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md), tracker [#87](https://github.com/sky2464/Agtoosa/issues/87). Umbrellas [#20](https://github.com/sky2464/Agtoosa/issues/20), [#23](https://github.com/sky2464/Agtoosa/issues/23), [#32](https://github.com/sky2464/Agtoosa/issues/32).

**Status (2026-12-24):** Waves 1 and 2 are delivered and their issues closed (PRs #121 to #159). Wave 3 is closed too: `DEV-170` shipped on GitHub Releases only (issue [#27](https://github.com/sky2464/Agtoosa/issues/27)). Waves 4 to 10 have nothing open, and the source AFC repository (#54) is archived. **Open:** only the paired comparison runs of EPIC-002, which the owner skipped (see [knowledge-coverage](knowledge-coverage.md)).

### Wave 1 — make AgToosa a complete workflow tool

Delivered and closed on 2026-12-16: DEV-220 (#76), DEV-200 (#55), DEV-201 (#56), DEV-225 (#89), DEV-226 (#90), DEV-227 (#91), DEV-228 (#92). Merged in PRs #121 to #127.

Wave 2 delivered so far (2026-12-16, one PR): DEV-243 (#107), DEV-237 (#101), DEV-255 (#119), DEV-217 (#73), DEV-232, DEV-244, DEV-245, DEV-230, DEV-231, DEV-229, DEV-233, DEV-242, DEV-241, DEV-253, DEV-206, DEV-207, DEV-208, DEV-213, DEV-215, DEV-214, DEV-184, DEV-185, DEV-190, DEV-246, DEV-247, DEV-248, DEV-249, DEV-250, DEV-251, DEV-252, DEV-202, DEV-203, DEV-204, DEV-205, DEV-256, DEV-257, DEV-258, DEV-259, DEV-260, DEV-196, DEV-186, DEV-187, DEV-193, DEV-194, DEV-195, DEV-191, DEV-192, DEV-189, DEV-183, DEV-234, DEV-235, DEV-236, DEV-238, DEV-239, DEV-240, DEV-209, DEV-211, DEV-212, DEV-216, DEV-222, DEV-224, DEV-210, DEV-218, DEV-219, DEV-221, DEV-223, DEV-254, DEV-180, DEV-181, DEV-182, DEV-188, DEV-261. Remaining rows keep their original numbers.

### Wave 2 — finish the lifecycle, trust gates and core guards

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|

### Wave 3 — operate and extend

Nothing open. DEV-170 shipped 2026-12-24.

### Wave 4 — planning views and long tail

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|

### Wave 5 — legacy workflow migration fidelity (delivered 2026-12-24)

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|

### Wave 6 — EPIC-003 trusted, current answers and complete content coverage (delivered 2026-12-24)

Order: Wave 5 first, then DEV-273, DEV-274, and DEV-275 last (needs frozen corpora and hardware). These close the remaining EPIC-002 acceptance boxes.

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|

### Wave 7 — EPIC-004 end-state knowledge OS (delivered 2026-12-23)

[EPIC-004](specs/epic-004-end-state-knowledge-os.md): one graph for the project, spec-driven enforcement, agentic project management, a measured coding optimizer, and a scanner that builds graphs for other projects. DEV-278 to DEV-286 are merged and listed under Delivered. The DEV-281 dispatcher was tested with a fake adapter; its first run with a real coding agent is DEV-289 AC-9.

### Wave 8 — EPIC-005 one connected product (delivered 2026-12-23)

[EPIC-005](specs/epic-005-one-connected-product.md) joins the graph, specs, plan and optimizer into one loop behind six commands, `/ag` chat and Studio. DEV-287 to DEV-291 are shipped and listed under Delivered. Advanced commands are hidden from the default lists, not retired.

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|

### Wave 9 — EPIC-006 safe, visible agent runs (delivered 2026-12-23)

[EPIC-006](specs/epic-006-safe-visible-agent-runs.md): recovery for interrupted dispatches, a Studio session token, handoff notes with agent fallback, and a read-only Studio view of runs. DEV-294 to DEV-297 are shipped and listed under Delivered.

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|

### Wave 10 — slash commands that use the graph (delivered 2026-12-24)

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|

### Wave 11 — safety checks that do what they say

From the 2026-12-24 architecture review. Each story fixes a fault that was reproduced. Build DEV-312 before DEV-313.

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|

### Wave 12 — safe parallel AI builds (delivered 2026-12-30)

Enforced work-package DAG, graph-aware parallel gate and worktree lanes for `/ag-plan` and `/ag-build`. It improves on the agent-instructed legacy orchestration and worktree docs.

| # | Story | Title | Issue | Spec | Parallel |
|---|---|---|---|---|---|

### Wave 13 — v0.0.7: Rust and Swift proof, and legacy parity

DEV-342 first: it is small and unblocks Rust and Swift projects. Then the legacy parity stories. Build DEV-325 before DEV-339, DEV-335 before DEV-336, and DEV-334 before DEV-338. DEV-340 (Wave 12) is done and also ships in v0.0.7.

| # | Story | Title | Issue | Spec | Parallel |
|---|---|---|---|---|---|

### Wave 14: Stabilization, 0.0.8 and 0.0.9 (implementation complete)

Eight 0.0.8 stories addressed indexing, benchmarks, impact analysis, queue execution, shipping, plan merges, MCP errors and editor behavior. The four 0.0.9 stories followed with graph batching, release checks and modular CLI and MCP interfaces. See the Delivered rows for the individual specifications and the release table for status.

### Wave 15: Trusted engineering and autonomous delivery, 0.1.0

Start independent foundations together. Client work follows the trust contract; dispatch follows provider and routing work. The delivery loop needs the verdict, dispatch and controls. Qualify the combined product last. Each spec contains its file boundaries and verification command.

### Wave 16: Safe upgrades and legacy compatibility, 0.1.1

Build in queue order. Establish repeatable migration and rollback first, then preserve criterion evidence, repair tracked paths and verified hooks, and finally enable automatic updates with a single optional confirmation. The stories share migration wiring; parallelize only within validated work packages.

| # | Story | Title | Issue | Spec | Parallel |
|---|---|---|---|---|---|

### Wave 17: Migration fixes from the first real project, 0.1.2

Build in queue order, one story at a time: all three change the migration planner. Keep custom hooks without blocking, make ID conversion opt-in, then report every blocker at once and let the tool update past a blocked project. The last story holds the release test on a DreamToosa-shaped project.

### Wave 18: Invisible Engineering, 0.1.7

**Planning safeguard:** Full plans and specs retain the smart interview, even for detailed requests. Ask one short question per turn, based on the original goal, current project evidence and previous answers. Stop when scope and success are clear, not at a question count. Pause rather than loop on unresolved blockers. See DEV-411, DEV-412 and DEV-418.
**Planning safeguard:** Full plans and specs retain the smart interview, even for detailed requests. Ask one short question per turn, based on the original goal, current project evidence and previous answers. Stop when scope and success are clear, not at a question count. Pause rather than loop on unresolved blockers. See DEV-411, DEV-412 and DEV-418.
See the [session decisions, end-to-end journeys and follow-up backlog](architecture/invisible-engineering.md) for the release contract and proposed project intelligence, delivery and Studio milestones.

After project activation, ordinary requests should reach a verified outcome without a slash command. Questions stay read-only. Use the smallest safe workflow and preserve user authorization for external effects. The first two independent stories are routing and evidence reuse.

Build order: 409 + 413, then 410 + 411, then 412, then 414 + 416, then 415 + 417, then 418. The final benchmark checks quality as well as latency. These are dependency groups, not permission to bypass file or graph conflict checks.

| # | Story | Title | Issue | Spec | Parallel |
|---|---|---|---|---|---|

Already delivered and closed on 2026-12-15 as part of the Agtoosa2 to AgToosa swap: tracker issues #16, #17, #18, #19, #21, #22, #24, #25, #26, #28, #29, #30, #31, #33, #34, #35, #36 (DEV-001 to DEV-063 in this repo).

---
## Legacy workflow migration and design reference

The legacy workflow pack is pinned to `sky2464/AgToosa-legacy` release `v0.3.64` at commit `3f0ea7a` (https://github.com/sky2464/AgToosa-legacy/tree/3f0ea7a). Its ideas are ported into this repo's CLI, skills and specs; source citations in `docs/specs/` use that same commit. Verified by `tests/test_master_plan_reference.py`.

### Legacy workflow document map

| Legacy document (3f0ea7a) | Current equivalent |
|---|---|
| `AgToosa_Next.md` | `agtoosa next` (`dry` and `pick` subcommands), `/ag-*` commands, DEV-225 / DEV-268 |
| `AgToosa_Init.md`, `AgToosa_Goal.md` | `agtoosa init` / `goal` and the context files, DEV-226 |
| `AgToosa_Spec.md`, `SPEC-FORMAT.md` | `agtoosa spec new`, `amend`, `approve`, `verify`, `docs/specs/spec-DEV-*.md`, DEV-227 / DEV-267 |
| `AgToosa_Build.md` | `agtoosa build --done --test`, `agtoosa task`, DEV-228 |
| `AgToosa_Ship.md`, `AgToosa_Retro.md`, `AgToosa_Readiness.md` | `agtoosa ship` with `--readiness`, `--release`, `retro`, DEV-230 |
| `AgToosa_Status.md`, `AgToosa_Dashboard.md`, `AgToosa_StatusGuide.md` | `/ag-status` (read-only Master-Plan review), `agtoosa status plan`, `readiness`, `git` and `agtoosa plan`, DEV-241 |
| legacy registry and adapter docs | `agtoosa registry`, `agtoosa catalog`, the adapter matrix, DEV-233 / DEV-234 |
| legacy migrate, update, lock and transaction libraries | `agtoosa migrate legacy`, DEV-242 / DEV-266 |

### Command rename map

Legacy `/agtoosa-*` slash commands were renamed to `/ag-*`: `/agtoosa-next` → `/ag`, `/agtoosa-spec` → `/ag-plan`, `/agtoosa-build` → `/ag-build`, `/agtoosa-ship` → `/ag-ship`, `/agtoosa-status` → `/ag-status` and `/agtoosa-handoff` → `/ag-handoff` (opt-in). The later `/agi-*` engine commands and `/ag-next` were folded into `/ag-*` by DEV-349; see [the simple flow](simple-flow.md). Old names appear only in historical notes like this one.

### Approval and project-management deltas

- **Approval:** Legacy `AgToosa_Next.md` let an `/agtoosa-next` invocation count as approval at phase gates (Sequential Approval Contract). This repo replaces it with a signed approval record written by `agtoosa spec approve` (approver defaults to git `user.name` or the OS user, optional `--by NAME`, verified by `agtoosa spec verify`). Since DEV-311 (2026-12-24) that signature is optional: building and shipping do not wait for it unless `.agtoosa/policy.yml` sets `approvals.require_signature: true`. Deploy and maintenance actions remain human-only.
- **Plan schema:** Legacy `template/Docs/Master-Plan.md` used Project Charter, Active Cycle, Active Tasks, Manual/Deferred Tasks, Blocked, Backlog, Epics, Completed This Cycle and Update Log sections with status emoji, Cycle state, capacity and T-shirt estimates. This repo keeps the Project Charter, uses the `## Next Development Queue` wave tables here for ordering, puts story detail and tasks in `docs/specs/spec-DEV-*.md`, and uses `docs/plan/plan.json` (via `agtoosa plan`) for dependencies, scheduling, capacity and board, list and timeline views. The remaining historical sections in this file are archive records.

### Legacy id migration ledger

The [legacy migration ledger](legacy-migration-ledger.md) maps every legacy id from `DEV-157` to `DEV-224` to its disposition.

- Epics carried by their story ranges: `DEV-157`, `DEV-158`, `DEV-197`, `DEV-198`.
- Delivered through the Agtoosa2 source stories: `DEV-159`, `DEV-160`, `DEV-161`, `DEV-162`, `DEV-163`, `DEV-164`, `DEV-165`, `DEV-166`, `DEV-167`, `DEV-168`, `DEV-169`, `DEV-171`, `DEV-172`, `DEV-173`, `DEV-174`, `DEV-175`, `DEV-176`, `DEV-177`, `DEV-178`, `DEV-179`.
- Ported and shipped: `DEV-170` (issue #27).
- Ported and Done: `DEV-180`, `DEV-181`, `DEV-182`, `DEV-183`, `DEV-184`, `DEV-185`, `DEV-186`, `DEV-187`, `DEV-188`, `DEV-189`, `DEV-190`, `DEV-191`, `DEV-192`, `DEV-193`, `DEV-194`, `DEV-195`, `DEV-196`, `DEV-202`, `DEV-203`, `DEV-204`, `DEV-205`, `DEV-206`, `DEV-207`, `DEV-208`, `DEV-209`, `DEV-210`, `DEV-211`, `DEV-212`, `DEV-213`, `DEV-214`, `DEV-215`, `DEV-216`, `DEV-217`, `DEV-218`, `DEV-219`, `DEV-221`, `DEV-222`, `DEV-223`, `DEV-224`.
- Superseded by the AgToosa v1.0.0 Python core: `DEV-199`.
- Delivered with spec records: `DEV-200` ([spec](specs/spec-DEV-200-hook-guard-layer.md)), `DEV-201` ([spec](specs/spec-DEV-201-workflows-as-on-demand-skills.md)), `DEV-220` ([spec](specs/spec-DEV-220-ag2sa-defect-fixes.md)).

---

## Delivered milestones

All previous milestones and foundation gates have been delivered, verified, and archived in [docs/archive/Master-Plan-Archive.md](archive/Master-Plan-Archive.md).

| Milestone | Cycles | Delivered Capabilities | Verification Fixtures | Archive Link |
|---|---|---|---|:---:|
| **Milestone 1 (v0.2.0-alpha)** | DEV-001, DEV-002 | AST Knowledge Graph Core, SQLite FTS5, Incremental Sync, Path & Impact Queries | `test_parser.py`, `test_store.py`, `test_query.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-1-knowledge-engine-core-v020-alpha) |
| **Milestone 2 (v0.2.0-beta)** | DEV-003, DEV-004 | Lifecycle Integration, Context Compilation (RAG), Native MCP Server | `test_lifecycle.py`, `test_mcp.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-2-lifecycle-integration--agent-context-v020-beta) |
| **Milestone 3 (v0.2.0-rc.2)** | DEV-005–DEV-008 | C4 Visualizer, Polyglot Parsers, Zero-Trust Security Sandbox, Streaming Scale | `test_visualizer.py`, `test_polyglot.py`, `test_security.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-3-production-hardening-scale--breadth-v020-rc2) (tracker only) |
| **Milestone 4 (v0.2.0-GA)** | DEV-009, DEV-010 | Continuous Watcher, Git Hooks, Review Intelligence, Architectural Memory Bank | `test_watcher.py`, `test_intelligence.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-4-operational-intelligence--automation-v020-ga) (tracker only) |
| **Milestone 5 (v0.2.x)** | DEV-011–DEV-014 | CI/CD PR Gate, Standalone Packaging, IDE Extension, Hybrid GraphRAG v2 | `test_ci_gate.py`, `test_extension.py`, `test_hybrid_rag.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-5-ecosystem-packaging--cicd-intelligence-v02x) (tracker only) |
| **Milestone 6 (v0.3.0)** | DEV-015, DEV-016 | Cross-Repo Federation, Contract Bindings, Monorepo Package Boundaries | `test_federation.py`, `test_monorepo.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-6-enterprise-federation--microservices-v030) (tracker only) |
| **Milestone 7 (v0.3.5)** | DEV-017, DEV-018 | OpenTelemetry Heatmap Overlay, Production Blast Radius | `test_telemetry.py`, `test_production_impact.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-7-runtime-observability--dynamic-heatmaps-v035) (tracker only) |
| **Milestone 8 (v0.4.0)** | DEV-019, DEV-020 | Autonomous Cycle Decoupling, Dead Code & Zombie Symbol Pruning | `test_decoupler.py`, `test_dead_code.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-8-autonomous-architecture-refactoring-engine-v040) (tracker only) |
| **Milestone 9 (v0.4.1)** | DEV-021–DEV-024 | Modular Studio Web, AST Patch Engine, Two-Way Studio Actions, Pre-Push Daemon | `test_studio_server.py`, `test_refactor_engine.py`, `test_guard.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-9-autonomous-code-actions--2-way-studio-sync-v041) (tracker only) |
| **Milestone 10 (v0.4.2)** | DEV-025, DEV-026 | Framework DI & Dynamic Routes, Async Message Queue & Event Bus Lineage | `test_framework_semantics.py`, `test_event_lineage.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-10-deep-polyglot-framework-semantics--distributed-event-lineage-v042) |
| **Milestone 11 (v0.5.0)** | DEV-027 | VS Code / Cursor In-Editor Gutter CodeLens & Marketplace Packaging | `test_extension.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-11-real-time-developer-surface--in-editor-codelens-v050) |
| **Milestone 12 (v0.6.0)** | DEV-028–DEV-032 | C4 Architecture-as-Code, PR Review Bot, Distributed Tracing, PR Repair, Benchmarking CI | `test_c4.py`, `test_pr_bot.py`, `test_distributed_traces.py`, `test_pr_repair.py`, `test_benchmark.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-12-cicd-pull-request-governance--deep-lineage-v060) |
| **Foundation Gate (EPIC-001)** | DEV-040–DEV-049 | Trusted Knowledge Intelligence, Scoped Identity, Parity Ledger, Semantic Gateway | `test_parser_capabilities.py`, `test_symbol_resolution.py`, `test_semantic_gateway.py` | [View Archive](archive/Master-Plan-Archive.md#foundation-gate-epic-001--trusted-knowledge-intelligence-dev-040049) |
| **Milestone 14 (v0.7.0)** | DEV-033–DEV-037 | Multimodal Ingestion, Living C4 Wiki, Zero-Trust Extraction, Socratic Audit, Universal Skill | `test_multimodal_drift.py`, `test_living_wiki.py`, `test_semantic_extraction.py`, `test_socratic_audit.py`, `test_universal_skill.py` | [View Archive](archive/Master-Plan-Archive.md#milestone-14-multimodal-ingestion-living-c4-architecture-wiki--verified-knowledge-intelligence-v070--v080) |
| **Milestone 15 (v0.9.0)** | DEV-038 | Architecture Attestation | `test_attestation.py` | [Spec](specs/spec-DEV-038-zero-knowledge-attestation.md) |
| **Milestone 15 (v0.9.0)** | DEV-039 | Cross-Language Microservice Synthesis | `test_synthesis.py` | [Spec](specs/spec-DEV-039-microservice-synthesis.md) |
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
| **Milestone 19 (v0.9.10)** | DEV-060 | Zero-Friction Autopilot Governance (`autopilot` alias for `agent-init`) | `test_agent_rules.py`, `test_cli.py` | [Spec](archive/specs/spec-DEV-060-zero-friction-autopilot-governance.md) |
| **Milestone 19 (v0.9.11)** | DEV-061 | Self-Update CLI & Cross-Platform Distribution (`update`/`upgrade`, `install.ps1` parity) | `test_cli.py`, `test_distribution.py` | [Spec](specs/spec-DEV-061-self-update-and-cross-platform-distribution.md) |
| **Milestone 20 (v1.1.0)** | DEV-062 | Interactive Scenario Playbooks & Step-by-Step Architecture Flow Stepper | `playbooks.js`, `network_view.js` | [Spec](specs/spec-DEV-062-interactive-scenario-playbooks.md) |
| **Milestone 20 (v1.1.0)** | DEV-063 | Strict 4-Tier Directional Pipeline Swimlane Layout | `swimlane_layout.js`, `network_view.js` | [Spec](specs/spec-DEV-063-horizontal-pipeline-swimlane-dag.md) |
| **Milestone 20 (v1.1.0)** | DEV-070 | Hierarchical Semantic Zoom & Subsystem Drilldown Engine | `lod_engine.js`, `network_view.js` | [Spec](specs/spec-DEV-070-hierarchical-semantic-zoom-and-drilldown.md) |
| **Milestone 20 (v1.1.0)** | DEV-071 | Feature & User Story Slice Lens | `store.py`, `visualizer.py`, `network_view.js` | [Spec](specs/spec-DEV-071-feature-story-slice-lens.md) |

---

> **Numbering note (2026-12-15):** this repo took over the AgToosa name. New stories start at **DEV-225** so they never collide with the legacy Bash series (DEV-001..224). DEV-001..071 in this file are the former Agtoosa2 series.

## Delivered

| Story | Title | Status | Spec |
|---|---|---|---|
| DEV-262 | Master-Plan truth and legacy design reference | Shipped 2026-12-18 | [spec](archive/specs/spec-DEV-262-master-plan-truth-and-legacy-design-reference.md) |
| DEV-263 | Legacy ID migration ledger and missing story records | Shipped 2026-12-18 | [spec](archive/specs/spec-DEV-263-legacy-id-migration-ledger-and-missing-story-records.md) |
| DEV-264 | Pin and correct legacy design citations across ported specs | Shipped 2026-12-18 | [spec](archive/specs/spec-DEV-264-pin-and-correct-legacy-design-citations-across-ported-specs.md) |
| DEV-267 | Align spec authoring and parsing with SPEC-FORMAT and the Master-Plan queue | Shipped 2026-12-18 | [spec](archive/specs/spec-DEV-267-align-spec-authoring-and-parsing-with-spec-format-and-the-ma.md) |
| DEV-265 | Reconcile dropped legacy acceptance criteria in DEV-180 to DEV-196 | Shipped 2026-12-18 | [spec](archive/specs/spec-DEV-265-reconcile-dropped-legacy-acceptance-criteria-in-dev-180-to-d.md) |
| DEV-266 | Fix agtoosa migrate legacy for the real legacy project layout | Shipped 2026-12-18 | [spec](archive/specs/spec-DEV-266-fix-agtoosa-migrate-legacy-for-the-real-legacy-project-layou.md) |
| DEV-268 | Align agtoosa next with DEV-225 tributary and approval scope | Shipped 2026-12-18 | [spec](archive/specs/spec-DEV-268-align-agtoosa-next-with-dev-225-tributary-and-approval-scope.md) |
| DEV-269 | Connect documented installer scripts so health reports zero isolated nodes | Shipped 2026-12-18 | [spec](archive/specs/spec-DEV-269-connect-documented-installer-scripts-so-health-reports-zero-.md) |
| DEV-270 | Resolve scoped test calls and imports into verifies proofs | Shipped 2026-12-19 | [spec](archive/specs/spec-DEV-270-resolve-scoped-test-calls-and-imports-into-verifies-proofs.md) |
| DEV-180 | Calm conversational start — say hi, pick a project, then work | Done | [spec](specs/spec-DEV-180-calm-conversational-start-say-hi-pick-a-project-then-work.md) |
| DEV-181 | Lean token budget — light first start and lean context per slice | Done | [spec](specs/spec-DEV-181-lean-token-budget-light-first-start-and-lean-context-per-sli.md) |
| DEV-182 | Role agents and per-job model routing | Done | [spec](specs/spec-DEV-182-role-agents-and-per-job-model-routing.md) |
| DEV-183 | Token and cost usage reporting by model | Done | [spec](specs/spec-DEV-183-token-and-cost-usage-reporting-by-model.md) |
| DEV-184 | Right-Sized Testing — Tests Only When Needed or Asked | Done | [spec](specs/spec-DEV-184-right-sized-testing.md) |
| DEV-185 | Protect Framework Files — Maintenance Mode | Done | [spec](specs/spec-DEV-185-protect-framework-files-maintenance-mode.md) |
| DEV-186 | Isolated test home for dogfood copies | Done | [spec](specs/spec-DEV-186-isolated-test-home-for-dogfood-copies.md) |
| DEV-187 | One-click updates with migrations and post-update health check | Done | [spec](specs/spec-DEV-187-one-click-updates-with-migrations-and-post-update-health-che.md) |
| DEV-188 | Multi-project workspace — adopt apps and propagate updates | Done | [spec](specs/spec-DEV-188-multi-project-workspace-adopt-apps-and-propagate-updates.md) |
| DEV-189 | Plan integrity checks: one truth, nothing drops, can't drift | Done | [spec](specs/spec-DEV-189-plan-integrity-checks-one-truth-nothing-drops-can-t-drift.md) |
| DEV-190 | Safe Tool Use, Secrets Scan & Undo for File-Writing Commands | Done | [spec](specs/spec-DEV-190-safe-tool-use-secrets-scan-undo.md) |
| DEV-191 | Connectors and add-ons load only when needed | Done | [spec](specs/spec-DEV-191-connectors-and-add-ons-load-only-when-needed.md) |
| DEV-192 | Same behaviour across AI tools | Done | [spec](specs/spec-DEV-192-same-behaviour-across-ai-tools.md) |
| DEV-193 | Stack-aware package checks and workspace notes placement | Done | [spec](specs/spec-DEV-193-stack-aware-package-checks-and-workspace-notes-placement.md) |
| DEV-194 | Architecture map check for the framework itself | Done | [spec](specs/spec-DEV-194-architecture-map-check-for-the-framework-itself.md) |
| DEV-195 | Optional external type-safety hook, off by default | Done | [spec](specs/spec-DEV-195-optional-external-type-safety-hook-off-by-default.md) |
| DEV-196 | Keep-awake helper for long agent runs | Done | [spec](specs/spec-DEV-196-keep-awake-helper-for-long-agent-runs.md) |
| DEV-200 | Rules enforced by hooks, not prose — one guard layer for Claude, Cursor and Codex | Done | [spec](specs/spec-DEV-200-hook-guard-layer.md) |
| DEV-201 | Workflows as on-demand skills — shrink what loads up front | Done | [spec](specs/spec-DEV-201-workflows-as-on-demand-skills.md) |
| DEV-202 | Interactive plan views — board, list, timeline and portfolio over the plan | Done | [spec](specs/spec-DEV-202-interactive-plan-views-board-list-timeline-and-portfolio-ove.md) |
| DEV-203 | Story dependencies with auto-scheduling and critical path | Done | [spec](specs/spec-DEV-203-story-dependencies-with-auto-scheduling-and-critical-path.md) |
| DEV-204 | Capacity planning — people, working days and load vs estimates | Done | [spec](specs/spec-DEV-204-capacity-planning-people-working-days-and-load-vs-estimates.md) |
| DEV-205 | AI plan copilot — risk, optimization and insight suggestions with accept/ignore | Done | [spec](specs/spec-DEV-205-ai-plan-copilot-risk-optimization-and-insight-suggestions-wi.md) |
| DEV-206 | Enforced dependency freshness and vulnerability check across registries | Done | [spec](specs/spec-DEV-206-dependency-freshness-and-vulnerability-check.md) |
| DEV-207 | Configurable code-structure guardrails with enforcement levels | Done | [spec](specs/spec-DEV-207-code-structure-guardrails-with-enforcement-levels.md) |
| DEV-208 | Security validation at every stage with a compliance report | Done | [spec](specs/spec-DEV-208-security-validation-at-every-stage-with-compliance-report.md) |
| DEV-209 | Stack detection that generates matching skills | Done | [spec](specs/spec-DEV-209-stack-detection-that-generates-matching-skills.md) |
| DEV-210 | Architecture-first scaffolding and pattern validation | Done | [spec](specs/spec-DEV-210-architecture-first-scaffolding-and-pattern-validation.md) |
| DEV-211 | Engineering skill library from AiToosa and DevToosa | Done | [spec](specs/spec-DEV-211-engineering-skill-library-from-aitoosa-and-devtoosa.md) |
| DEV-212 | Kiro platform adapter | Done | [spec](specs/spec-DEV-212-kiro-platform-adapter.md) |
| DEV-213 | Project constitution checked by every spec and plan | Done | [spec](specs/spec-DEV-213-project-constitution-checked-by-every-spec.md) |
| DEV-214 | Deterministic skill routing with priorities, fallback and catalog governance | Done | [spec](specs/spec-DEV-214-deterministic-skill-routing-priorities-fallback-governance.md) |
| DEV-215 | Spec quality gates — clarify, requirements checklist and cross-artifact analysis | Done | [spec](specs/spec-DEV-215-spec-quality-gates-clarify-checklist-analyze.md) |
| DEV-216 | User-global install — AgToosa available in every repo without per-repo files | Done | [spec](specs/spec-DEV-216-user-global-install-agtoosa-available-in-every-repo-without-.md) |
| DEV-217 | Evidence decision core — four-state evidence, obligations and guarded completion | Done | [spec](specs/spec-DEV-217-evidence-decision-core.md) |
| DEV-218 | Stale-evidence tracking — reevaluate when inputs change | Done | [spec](specs/spec-DEV-218-stale-evidence-tracking-reevaluate-when-inputs-change.md) |
| DEV-219 | Decision-focused next step | Done | [spec](specs/spec-DEV-219-decision-focused-next-step.md) |
| DEV-220 | Resolve defects Ag2sa reproduced in AgToosa and Agtoosa2 | Done | [spec](specs/spec-DEV-220-ag2sa-defect-fixes.md) |
| DEV-221 | Adaptive experience level | Done | [spec](specs/spec-DEV-221-adaptive-experience-level.md) |
| DEV-222 | Out-of-repo mode — keep AgToosa state outside the code folder | Done | [spec](specs/spec-DEV-222-out-of-repo-mode-keep-agtoosa-state-outside-the-code-folder.md) |
| DEV-223 | Proposes, you approve — logged overrides of security and architecture concerns | Done | [spec](specs/spec-DEV-223-proposes-you-approve-logged-overrides-of-security-and-archit.md) |
| DEV-224 | Detect installed AI CLIs and install only their adapters | Done | [spec](specs/spec-DEV-224-detect-installed-ai-clis-and-install-only-their-adapters.md) |
| DEV-225 | `agtoosa next` — one-phase lifecycle router over Master-Plan and specs | Done | [spec](specs/spec-DEV-225-agtoosa-next-one-phase-lifecycle-router-over-master.md) |
| DEV-226 | `agtoosa init` and `goal` — project intake, context files and readiness gates | Done | [spec](specs/spec-DEV-226-agtoosa-init-and-goal-project-intake-context-files.md) |
| DEV-227 | Spec authoring flow — interview, goal contract, acceptance criteria, work packages and approval gate | Done | [spec](specs/spec-DEV-227-spec-authoring-flow-interview-goal-contract-acceptance-criteria.md) |
| DEV-228 | `agtoosa build` and `task` — TDD slices, per-task commits and lightweight task capture | Done | [spec](specs/spec-DEV-228-agtoosa-build-and-task-tdd-slices-per-task.md) |
| DEV-229 | `agtoosa debug` and `qa` — six-phase diagnosis loop and AC-mapped QA runs | Done | [spec](specs/spec-DEV-229-agtoosa-debug-and-qa-six-phase-diagnosis-loop.md) |
| DEV-230 | Ship phase — release readiness, changelog, archive and retrospective | Done | [spec](specs/spec-DEV-230-ship-phase-release-readiness-changelog-archive-and-retrospective.md) |
| DEV-231 | Logical-unit revert — undo a story, phase or task, not a commit hash | Done | [spec](specs/spec-DEV-231-logical-unit-revert-undo-a-story-phase-or.md) |
| DEV-232 | Deterministic verifier gates, CI gate example and delivery evidence profiles | Done | [spec](specs/spec-DEV-232-deterministic-verifier-gates-ci-gate-example-and-delivery.md) |
| DEV-233 | Platform adapters with compatibility tiers and behavioural conformance scenarios | Done | [spec](specs/spec-DEV-233-platform-adapters-with-compatibility-tiers-and-behavioural-conformance.md) |
| DEV-234 | Registry, catalog and official packs with verified install | Done | [spec](specs/spec-DEV-234-registry-catalog-and-official-packs-with-verified-install.md) |
| DEV-235 | Handoff capsules and result import gate | Done | [spec](specs/spec-DEV-235-handoff-capsules-and-result-import-gate.md) |
| DEV-236 | Parallel work packages, worktree lanes and project specialists | Done | [spec](specs/spec-DEV-236-parallel-work-packages-worktree-lanes-and-project-specialists.md) |
| DEV-237 | Policy-as-code — one repo-local boundary contract for paths, tools, network, secrets and approvals | Done | [spec](specs/spec-DEV-237-policy-as-code-one-repo-local-boundary-contract.md) |
| DEV-238 | Tracker sync — GitHub Issues and Linear mirror with proposal-only import | Done | [spec](specs/spec-DEV-238-tracker-sync-github-issues-and-linear-mirror-with.md) |
| DEV-239 | Change-aware delivery — frozen baseline, drift impact and adaptive rigor | Done | [spec](specs/spec-DEV-239-change-aware-delivery-frozen-baseline-drift-impact-and.md) |
| DEV-240 | Cross-framework interchange with Spec Kit, OpenSpec, BMAD and Kiro formats | Done | [spec](specs/spec-DEV-240-cross-framework-interchange-with-spec-kit-openspec-bmad.md) |
| DEV-241 | Plan health, readiness and local dashboard | Done | [spec](specs/spec-DEV-241-plan-health-readiness-and-local-dashboard.md) |
| DEV-242 | Legacy upgrade path — move projects scaffolded by AgToosa-legacy onto AgToosa | Done | [spec](specs/spec-DEV-242-legacy-upgrade-path-move-projects-scaffolded-by-agtoosa.md) |
| DEV-243 | Tamper-resistant approval gates — agents cannot approve themselves | Done | [spec](specs/spec-DEV-243-tamper-resistant-approval-gates-agents-cannot-approve-themselves.md) |
| DEV-244 | SARIF 2.1.0 output and a stable exit-code contract | Done | [spec](specs/spec-DEV-244-sarif-2-1-0-output-and-a-stable.md) |
| DEV-245 | Honest coverage receipts — say what was not examined; incomplete is not a pass | Done | [spec](specs/spec-DEV-245-honest-coverage-receipts-say-what-was-not-examined.md) |
| DEV-246 | Untrusted-input safety for PR bot and repair — injection-safe rendering and fork isolation | Done | [spec](specs/spec-DEV-246-untrusted-input-safety-for-pr-bot-and-repair.md) |
| DEV-247 | Threat modeling, SBOM and PII redaction in the lifecycle | Done | [spec](specs/spec-DEV-247-threat-modeling-sbom-and-pii-redaction-in-the.md) |
| DEV-248 | Cache-aware session economics — measure cache reads vs writes and avoid chatter turns | Done | [spec](specs/spec-DEV-248-cache-aware-session-economics-measure-cache-reads-vs.md) |
| DEV-249 | Usage-limit-aware run queue for unattended agent work | Done | [spec](specs/spec-DEV-249-usage-limit-aware-run-queue-for-unattended-agent.md) |
| DEV-250 | Zero-token live status for agent runs | Done | [spec](specs/spec-DEV-250-zero-token-live-status-for-agent-runs.md) |
| DEV-251 | Scheduled maintainer routine — multi-repo review with circuit breaker and cross-run memory | Done | [spec](specs/spec-DEV-251-scheduled-maintainer-routine-multi-repo-review-with-circuit.md) |
| DEV-252 | Agent memory and identity layers with curation | Done | [spec](specs/spec-DEV-252-agent-memory-and-identity-layers-with-curation.md) |
| DEV-253 | `agtoosa doctor` — one health check for install, hooks, graph, adapters and state | Done | [spec](specs/spec-DEV-253-agtoosa-doctor-one-health-check-for-install-hooks.md) |
| DEV-254 | Log and failure evidence ingestion linked to the graph | Done | [spec](specs/spec-DEV-254-log-and-failure-evidence-ingestion-linked-to-the.md) |
| DEV-255 | Cited context packets — `context explain`, freshness and coverage diagnostics | Done | [spec](specs/spec-DEV-255-cited-context-packets-context-explain-freshness-and-coverage.md) |
| DEV-256 | Status report from the plan and git history | Done | [spec](specs/spec-DEV-256-status-report-from-the-plan-and-git-history.md) |
| DEV-257 | Import and export a plan (CSV, JSON, YAML, MS Project XML) | Done | [spec](specs/spec-DEV-257-import-and-export-a-plan-csv-json-yaml-ms-project-xml.md) |
| DEV-258 | Effort estimates and actuals, with estimates from similar past work | Done | [spec](specs/spec-DEV-258-effort-estimates-and-actuals-with-estimates-from-similar-pas.md) |
| DEV-259 | What-if analysis on the plan | Done | [spec](specs/spec-DEV-259-what-if-analysis-on-the-plan.md) |
| DEV-260 | Opt-in rules on plan events | Done | [spec](specs/spec-DEV-260-opt-in-rules-on-plan-events.md) |
| DEV-261 | Human verification checkpoint at the end of each build phase | Done | [spec](specs/spec-DEV-261-human-verification-checkpoint-at-the-end-of-each-build-phase.md) |
| DEV-271 | Add acceptance criteria to EPIC-002 so traceability reports full proof | Shipped 2026-12-20 | [spec](archive/specs/spec-DEV-271-add-acceptance-criteria-to-epic-002-so-traceability-reports-.md) |
| DEV-273 | Trusted, current answers (EPIC-002 DEV-068 remainder) | Shipped 2026-12-21 | [spec](archive/specs/spec-DEV-273-trusted-current-answers.md) |
| DEV-274 | Complete content coverage: PDF, image, audio and manual-record preservation (EPIC-002 DEV-067/066 remainder) | Shipped 2026-12-21 | [spec](archive/specs/spec-DEV-274-complete-content-coverage.md) |
| DEV-277 | One-command onboarding for a new or existing repository | Shipped 2026-12-21 | [spec](specs/spec-DEV-277-one-command-new-repo-onboarding.md) |
| DEV-278 | Unified project knowledge graph | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-278-unified-project-knowledge-graph.md) |
| DEV-279 | Spec-driven enforcement: spec-to-code drift gate | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-279-spec-code-drift-gate.md) |
| DEV-280 | Agentic project manager | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-280-agentic-project-manager.md) |
| DEV-281 | Agent run orchestration from specs | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-281-agent-run-orchestration.md) |
| DEV-282 | Measured agentic coding optimizer | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-282-measured-context-optimizer.md) |
| DEV-283 | Scan any repository into a graph | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-283-scan-any-repository.md) |
| DEV-284 | Safe scanning of untrusted repositories | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-284-untrusted-repository-safety.md) |
| DEV-285 | Scan fleet, baselines and continuous rescan | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-285-scan-fleet-and-continuous-rescan.md) |
| DEV-286 | One bounded context optimizer with a certificate per pack | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-286-one-bounded-context-optimizer-with-a-certificate-per-pack.md) |
| DEV-287 | Graph that keeps itself current | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-287-graph-that-keeps-itself-current.md) |
| DEV-288 | Plan that maintains itself, with a forecast | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-288-plan-that-maintains-itself-with-a-forecast.md) |
| DEV-289 | One work order per step, through to a ready branch | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-289-one-work-order-per-step-through-to-a-ready-branch.md) |
| DEV-276 | Gold corpora with development and held-out partitions (EPIC-002 DEV-064 remainder) | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-276-gold-corpora-dev-held-out-partitions.md) |
| DEV-290 | Six commands and a small chat surface | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-290-six-commands-and-a-small-chat-surface.md) |
| DEV-291 | Studio as the full product | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-291-studio-as-the-full-product.md) |
| DEV-292 | Close critical Studio, gate and federation gaps | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-292-close-critical-studio-gate-and-federation-gaps.md) |
| DEV-293 | ag-ship releases and merges without asking | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-293-ag-ship-merges-without-asking.md) |
| DEV-294 | Recover an interrupted dispatch | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-294-recover-interrupted-dispatch.md) |
| DEV-295 | Require a session token for Studio writes | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-295-studio-session-token.md) |
| DEV-296 | Handoff notes and agent fallback | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-296-handoff-notes-and-agent-fallback.md) |
| DEV-297 | Studio view of agent runs | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-297-studio-runs-view.md) |
| DEV-298 | Guard allows Claude memory and scratch writes | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-298-guard-allows-claude-memory-and-scratch-writes.md) |
| DEV-299 | Onboarding says what it changed and what is left | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-299-onboarding-says-what-it-changed-and-what-is-left.md) |
| DEV-300 | Warn about old Agtoosa copies and fix the Homebrew formula | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-300-warn-about-old-agtoosa-copies-and-fix-the-homebrew-formula.md) |
| DEV-301 | Swift support: structure and owner-safe calls | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-301-swift-support-structure-and-owner-safe-calls.md) |
| DEV-302 | Plan health counts finished stories left in the queue | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-302-plan-health-counts-finished-stories-left-in-the-queue.md) |
| DEV-303 | ag-sync keeps GitHub issues matching the Master-Plan | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-303-ag-sync-keeps-github-issues-matching-the-master-plan.md) |
| DEV-304 | Agent instructions and memory that stay correct | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-304-agent-instructions-and-memory.md) |
| DEV-305 | New specs show the linked code and tests | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-305-new-specs-show-the-linked-code-and-tests.md) |
| DEV-306 | Explainer video source has an owner | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-306-explainer-video-source-has-an-owner.md) |
| DEV-307 | Release check reads the latest evidence run | Shipped 2026-12-23 | [spec](archive/specs/spec-DEV-307-release-check-reads-the-latest-evidence-run.md) |
| DEV-170 | Distribution — standalone binaries on GitHub Releases | Shipped 2026-12-24 | [spec](specs/spec-DEV-170-distribution-standalone-binaries-on-github-releases.md) |
| DEV-308 | Drift gate counts a spec archived in the same change | Shipped 2026-12-24 | [spec](archive/specs/spec-DEV-308-drift-gate-counts-a-spec-archived-in-the-same-change.md) |
| DEV-309 | An existing project with the older layout works after onboarding | Shipped 2026-12-24 | [spec](archive/specs/spec-DEV-309-an-existing-project-with-the-older-layout-works.md) |
| DEV-272 | Raise verified code-unit ratio to the 80 percent target with direct test proof | Shipped 2026-12-24 | [spec](archive/specs/spec-DEV-272-raise-verified-code-unit-ratio-to-the-80-percent-target-with.md) |
| DEV-275 | Pinned paired evaluation and release evidence ledger (EPIC-002 DEV-069 plan) | Shipped 2026-12-24 | [spec](archive/specs/spec-DEV-275-paired-evaluation-evidence-ledger.md) |
| DEV-310 | Slash commands do what they say, using the project graph | Shipped 2026-12-24 | [spec](archive/specs/spec-DEV-310-slash-commands-that-do-what-they-say.md) |
| DEV-311 | Building and shipping no longer wait for a signature | Done | [spec](specs/spec-DEV-311-building-and-shipping-no-longer-wait-for-a-signature.md) |
| DEV-316 | Planning interviews you and builds on each answer | Shipped 2026-12-24 | [spec](archive/specs/spec-DEV-316-planning-interviews-you-and-builds-on-each-answer.md) |
| DEV-317 | CI gate reviews the files the pull request changed | Shipped 2026-12-24 | [spec](archive/specs/spec-DEV-317-ci-gate-reviews-the-files-the-pull-request-changed.md) |
| DEV-312 | Refactor deletes only the symbol it was asked to delete | Shipped 2026-12-25 | [spec](archive/specs/spec-DEV-312-refactor-deletes-only-the-symbol-it-was-asked-to-delete.md) |
| DEV-313 | Every refactor keeps its own backup | Shipped 2026-12-25 | [spec](archive/specs/spec-DEV-313-every-refactor-keeps-its-own-backup.md) |
| DEV-314 | The GitHub Action works in any repository | Shipped 2026-12-25 | [spec](archive/specs/spec-DEV-314-the-github-action-works-in-any-repository.md) |
| DEV-315 | One bad request cannot stop the MCP server | Shipped 2026-12-25 | [spec](archive/specs/spec-DEV-315-one-bad-request-cannot-stop-the-mcp-server.md) |
| DEV-318 | Slash commands installed for every AI tool in the project | Shipped 2026-12-25 | [spec](archive/specs/spec-DEV-318-slash-commands-installed-for-every-ai-tool-in-the-project.md) |
| DEV-319 | Direct tests for sync_safely, require_human and open_store | Shipped 2026-12-25 | [spec](archive/specs/spec-DEV-319-direct-tests-for-sync-safely-require-human-and-open-store.md) |
| DEV-341 | Studio opens quickly, scans show only the graph, and built-in calls are not mislinked | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-341-studio-opens-quickly-and-built-in-calls-are-not-mislinked.md) |
| DEV-320 | Graph analysis depth: Leiden communities, path confidence, mixin edges, wider grammars | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-320-graph-analysis-depth-leiden-communities-path-confidence-mixi.md) |
| DEV-321 | Media and visual inputs: audio, video and image ingest | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-321-media-and-visual-inputs-audio-video-and-image-ingest.md) |
| DEV-322 | Portable graph outputs: agtoosa-out bundle with versioned JSON and guided report | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-322-portable-graph-outputs-agtoosa-out-bundle-with-versioned-jso.md) |
| DEV-323 | Wider distribution: plugin manifests, project installs, container and pre-commit | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-323-wider-distribution-plugin-manifests-project-installs-contain.md) |
| DEV-324 | Public proof: reproducible retrieval benchmarks and governance docs | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-324-public-proof-reproducible-retrieval-benchmarks-and-governanc.md) |
| DEV-343 | Every story belongs to a release version | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-343-every-story-belongs-to-a-release-version.md) |
| DEV-344 | Remove a whole Agtoosa setup with one command | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-344-remove-a-whole-agtoosa-setup-with-one-command.md) |
| DEV-345 | Ruby, PHP and Scala files are indexed through their grammars | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-345-ruby-php-and-scala-files-are-indexed-through-their-grammars.md) |
| DEV-346 | Install hints that work and updates that keep extras | Done | [spec](specs/spec-DEV-346-install-hints-that-work-and-updates-that-keep-extras.md) |
| DEV-347 | Graph build shows its progress | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-347-graph-build-shows-its-progress.md) |
| DEV-348 | Linking calls stays fast on a large project | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-348-linking-calls-stays-fast-on-a-large-project.md) |
| DEV-337 | Legacy parity: generator CLI options | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-337-legacy-parity-generator-cli-options.md) |
| DEV-342 | Rust and Swift in the spec drift gate | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-342-rust-and-swift-in-the-spec-drift-gate.md) |
| DEV-334 | Legacy parity: missing workflow guides | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-334-legacy-parity-missing-workflow-guides.md) |
| DEV-333 | Legacy parity: full official packs and pack validation | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-333-legacy-parity-full-official-packs-and-pack-validation.md) |
| DEV-325 | Legacy parity: Windows install and bootstrap | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-325-legacy-parity-windows-install-and-bootstrap.md) |
| DEV-335 | Legacy parity: published contract schemas and scenario corpus | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-335-legacy-parity-published-contract-schemas-and-scenario-corpus.md) |
| DEV-336 | Legacy parity: capsules, scenarios, proof graph, drift and product truth | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-336-legacy-parity-capsules-scenarios-proof-graph-drift-and-produ.md) |
| DEV-339 | Legacy parity: distribution and install experience | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-339-legacy-parity-distribution-and-install-experience.md) |
| DEV-340 | Safe parallel AI build orchestration | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-340-safe-parallel-ai-build-orchestration.md) |
| DEV-338 | Legacy parity: repository maintenance commands | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-338-legacy-parity-repository-maintenance-commands.md) |
| DEV-349 | Five everyday slash commands and docs that match the code | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-349-five-everyday-slash-commands-and-docs-that-match-the-code.md) |
| DEV-350 | The run queue keeps every command on Windows | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-350-the-run-queue-keeps-every-command-on-windows.md) |
| DEV-355 | Trust scenario, proof and capsule verdicts | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-355-trust-scenario-proof-and-capsule-verdicts.md) |
| DEV-357 | Prevent duplicate queue recovery and honor the workspace | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-357-prevent-duplicate-queue-recovery-and-honor-the-workspace.md) |
| DEV-356 | Keep invalid benchmarks out of CI passes and baselines | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-356-keep-invalid-benchmarks-out-of-ci-passes-and-baselines.md) |
| DEV-358 | Prevent story ID reuse and restore release evidence | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-358-prevent-story-id-reuse-and-restore-release-evidence.md) |
| DEV-359 | Bound queue execution and make benchmark and graph results deterministic | Shipped 2026-12-30 | [spec](archive/specs/spec-DEV-359-bound-queue-execution-and-make-benchmark-and-graph-results-d.md) |
| DEV-364 | Editor refactor actions work and cycle blueprints are fast | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-364-editor-refactor-actions-work-and-cycle-blueprints-are-fast.md) |
| DEV-363 | The benchmark check passes when no measurable code changed | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-363-the-benchmark-check-passes-when-no-measurable-code-changed.md) |
| DEV-353 | Parallel stories merge without plan conflicts | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-353-parallel-stories-merge-without-plan-conflicts.md) |
| DEV-361 | Refuse unsafe file names in a capsule result | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-361-refuse-unsafe-file-names-in-a-capsule-result.md) |
| DEV-365 | The plan file merges by story and update merges credit no bot | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-365-the-plan-file-merges-by-story-and-update-merges-credit-no-bo.md) |
| DEV-351 | Windows: the full suite passes | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-351-windows-the-full-suite-passes.md) |
| DEV-366 | Atomic indexing and parser recovery | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-366-atomic-indexing-and-parser-recovery.md) |
| DEV-367 | Trustworthy benchmark comparisons | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-367-trustworthy-benchmark-comparisons.md) |
| DEV-368 | Accurate caller counts and editor risk | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-368-accurate-caller-counts-and-editor-risk.md) |
| DEV-369 | Bounded queue retries and fairness | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-369-bounded-queue-retries-and-fairness.md) |
| DEV-370 | Recoverable story and version shipping | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-370-recoverable-story-and-version-shipping.md) |
| DEV-371 | Three-way release membership merges | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-371-three-way-release-membership-merges.md) |
| DEV-372 | Explicit MCP tool failure results | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-372-explicit-mcp-tool-failure-results.md) |
| DEV-373 | Editor telemetry and scoped Studio recovery | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-373-editor-telemetry-and-scoped-studio-recovery.md) |
| DEV-374 | Batch graph and telemetry lookups | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-374-batch-graph-and-telemetry-lookups.md) |
| DEV-375 | Release evidence and distribution consistency | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-375-release-evidence-and-distribution-consistency.md) |
| DEV-376 | CLI compatibility and modular registration | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-376-cli-compatibility-and-modular-registration.md) |
| DEV-377 | Modular MCP and interface parity | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-377-modular-mcp-and-interface-parity.md) |
| DEV-379 | Trustworthy onboarding and story parsing on existing projects | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-379-trustworthy-onboarding-and-story-parsing-on-existing-project.md) |
| DEV-380 | Confirm a slowdown before the performance check fails | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-380-confirm-a-slowdown-before-the-performance-check-fails.md) |
| DEV-381 | Explain graph confidence and freshness in one result | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-381-explain-graph-confidence-and-freshness-in-one-result.md) |
| DEV-382 | Measure graph performance at multiple scales | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-382-measure-graph-performance-at-multiple-scales.md) |
| DEV-383 | Verify AI delivery from evidence | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-383-verify-ai-delivery-from-evidence.md) |
| DEV-384 | Run command and native providers under one privacy policy | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-384-run-command-and-native-providers-under-one-privacy-policy.md) |
| DEV-385 | Choose eligible agents within hard limits | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-385-choose-eligible-agents-within-hard-limits.md) |
| DEV-388 | Control automation scope and checkpoints | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-388-control-automation-scope-and-checkpoints.md) |
| DEV-386 | Show graph trust across developer tools | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-386-show-graph-trust-across-developer-tools.md) |
| DEV-387 | Connect policy routing to isolated agent runs | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-387-connect-policy-routing-to-isolated-agent-runs.md) |
| DEV-389 | Run approved work until release or backlog completion | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-389-run-approved-work-until-release-or-backlog-completion.md) |
| DEV-390 | Qualify the verified delivery release | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-390-qualify-the-verified-delivery-release.md) |
| DEV-391 | Accept Windows command patch line endings before checking owned files | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-391-accept-windows-command-patch-line-endings-before-checking-ow.md) |
| DEV-392 | Make legacy migration repeatable and reversible | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-392-make-legacy-migration-repeatable-and-reversible.md) |
| DEV-393 | Read legacy criteria and convert IDs without losing evidence | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-393-read-legacy-criteria-and-convert-ids-without-losing-evidence.md) |
| DEV-394 | Repair tracked docs casing and verified obsolete hooks | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-394-repair-tracked-docs-casing-and-verified-obsolete-hooks.md) |
| DEV-395 | Check updates and migrate projects automatically with opt-outs | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-395-check-updates-and-migrate-projects-automatically-with-opt-ou.md) |
| DEV-399 | Ship a story without repeated checks | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-399-ship-a-story-without-repeated-checks.md) |
| DEV-400 | Scale CI to the change and let GitHub merge | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-400-scale-ci-to-the-change-and-let-github-merge.md) |
| DEV-396 | Recognise every original AgToosa hook and keep custom ones without blocking migration | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-396-recognise-every-original-agtoosa-hook-and-keep-custom-ones-w.md) |
| DEV-397 | Keep criterion IDs by default and make conversion an explicit complete choice | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-397-keep-criterion-ids-by-default-and-make-conversion-an-explici.md) |
| DEV-398 | Show every migration blocker at once and never let a project block the tool update | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-398-show-every-migration-blocker-at-once-and-never-let-a-project.md) |
| DEV-402 | Ship with one push and no waiting | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-402-ship-with-one-push-and-no-waiting.md) |
| DEV-401 | Run only the tests a change can break | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-401-run-only-the-tests-a-change-can-break.md) |
| DEV-403 | Report a timed-out agent as a timeout on every clock | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-403-report-a-timed-out-agent-as-a-timeout-on-every-clock.md) |
| DEV-404 | Show code the benchmark cannot time as a notice | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-404-show-code-the-benchmark-cannot-time-as-a-notice.md) |
| DEV-405 | Publish the version as part of ship | Shipped 2026-12-31 | [spec](archive/specs/spec-DEV-405-publish-the-version-as-part-of-ship.md) |
| DEV-406 | Update the public Homebrew tap with each release | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-406-update-the-public-homebrew-tap-with-each-release.md) |
| DEV-407 | Uninstall AgToosa from a project, the home folder or the machine | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-407-uninstall-agtoosa-from-a-project-the-home-folder-or-the-mach.md) |
| DEV-408 | Make the legacy migration preview readable and let it fix old paths | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-408-make-the-legacy-migration-preview-readable-and-let-it-fix-ol.md) |
| DEV-409 | Route ordinary project requests without slash commands | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-409-route-ordinary-project-requests-without-slash-commands.md) |
| DEV-410 | Activate reversible Autopilot in new and existing projects | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-410-activate-reversible-autopilot-in-new-and-existing-projects.md) |
| DEV-411 | Select a risk-based fast path for each change | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-411-select-a-risk-based-fast-path-for-each-change.md) |
| DEV-412 | Complete a requested change in one conversation | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-412-complete-a-requested-change-in-one-conversation.md) |
| DEV-413 | Refresh changed graph slices and reuse valid verification evidence | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-413-refresh-changed-graph-slices-and-reuse-valid-verification-ev.md) |
| DEV-414 | Report outcomes quietly with optional engineering detail | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-414-report-outcomes-quietly-with-optional-engineering-detail.md) |
| DEV-415 | Hand off release builds after a verified tag push | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-415-hand-off-release-builds-after-a-verified-tag-push.md) |
| DEV-416 | Resume interrupted work across assistant sessions | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-416-resume-interrupted-work-across-assistant-sessions.md) |
| DEV-417 | Capture requested ideas and explain real prerequisites | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-417-capture-requested-ideas-and-explain-real-prerequisites.md) |
| DEV-418 | Benchmark workflow friction and guard against regressions | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-418-benchmark-workflow-friction-and-guard-against-regressions.md) |
| DEV-423 | Moving a story to another release is not spec drift | Shipped 2027-01-01 | [spec](archive/specs/spec-DEV-423-moving-a-story-to-another-release-is-not-spec-drift.md) |
| DEV-425 | Clear Intel Mac brew error and quieter self-index tip | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-425-clear-intel-mac-brew-error-and-quieter-self-index-tip.md) |
| DEV-419 | Ship returns once auto-merge is on | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-419-ship-returns-once-auto-merge-is-on.md) |
| DEV-420 | Tag releases after merge in CI | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-420-tag-releases-after-merge-in-ci.md) |
| DEV-421 | Only fast checks block merging | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-421-only-fast-checks-block-merging.md) |
| DEV-422 | Build records proof so ship starts ready | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-422-build-records-proof-so-ship-starts-ready.md) |
| DEV-424 | Faster releases without the Intel Mac build | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-424-faster-releases-without-intel-mac.md) |
| DEV-426 | Studio never shows a wrong status | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-426-studio-never-shows-a-wrong-status.md) |
| DEV-427 | Studio's calm new look and layout | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-427-studio-s-calm-new-look-and-layout.md) |
| DEV-428 | Studio says what to do in plain words | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-428-studio-says-what-to-do-in-plain-words.md) |
| DEV-430 | Suggest shipping only when the review is current | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-430-suggest-shipping-only-when-the-review-is-current.md) |
| DEV-429 | Finish a task with one command | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-429-finish-a-task-with-one-command.md) |
| DEV-431 | Show failed checks and unfinished releases after shipping | Shipped 2027-01-02 | [spec](archive/specs/spec-DEV-431-show-failed-checks-and-unfinished-releases-after-shipping.md) |

## Tasks

| Task | Type | Title | State | Captured |
|---|---|---|---|---|
| TASK-001 | chore | Do: run `agtoosa adapters install` so the 5 drifted adapter files match the engine. Change only: `.cursor/rules/agtoosa.mdc`, `.github/copilot-instructions.md`, `.windsurfrules`, `AGENTS.md`, `CLAUDE.md`. Leave alone: user text outside managed blocks. Done when: `agtoosa parity` reports no differences. | Queued | 2026-12-25 |
