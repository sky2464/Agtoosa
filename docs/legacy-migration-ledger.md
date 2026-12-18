# Legacy ID migration ledger

Maps every legacy story and epic id in the `DEV-157` to `DEV-224` range from the AgToosa-legacy workflow pack to its disposition in AgToosa. The legacy source is pinned to `sky2464/AgToosa-legacy` release `v0.3.64` at commit `3f0ea7a`.

## Ledger

| Legacy ID | Legacy title | Disposition | New story / feature | Legacy source |
|---|---|---|---|---|
| DEV-157 | Epic: Knowledge Engine (Agtoosa2 merge) | epic — carried by 159–179 | Agtoosa2 source stories (see map below) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/Master-Plan.md) |
| DEV-158 | Epic: Flight Control Fold-In (AFC) | epic — carried by 180–196 | Flight Control port (same ids) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/Master-Plan.md) |
| DEV-159 | Feature: Knowledge Engine Core — Native Project Graph | delivered | DEV-001, DEV-002, DEV-008, DEV-040, DEV-041, DEV-042, DEV-043, DEV-057 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-159.md) |
| DEV-160 | Feature: Incremental Graph Updates, Watcher & Git Hooks | delivered | DEV-002, DEV-009, DEV-024 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-160.md) |
| DEV-161 | Feature: Graph-Driven Context Compilation (GraphRAG) for Every Phase | delivered | DEV-003, DEV-014, DEV-053 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-161.md) |
| DEV-162 | Feature: Native MCP Server for the Project Graph | delivered | DEV-004, DEV-009 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-162.md) |
| DEV-163 | Feature: Polyglot Language, Schema & Framework Coverage | delivered | DEV-006, DEV-025, DEV-026, DEV-040 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-163.md) |
| DEV-164 | Feature: Semantic Provider Gateway, Zero-Trust Extraction & Decision Provenance | delivered | DEV-007, DEV-035, DEV-047, DEV-049 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-164.md) |
| DEV-165 | Feature: Architecture Studio, C4 Architecture-as-Code & Living Wiki | delivered | DEV-005, DEV-021, DEV-023, DEV-028, DEV-034, DEV-056 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-165.md) |
| DEV-166 | Feature: Multimodal Ingestion & Visual Drift Detection | delivered | DEV-033 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-166.md) |
| DEV-167 | Feature: Review Intelligence, Drift Alarms, Socratic Audit & PR Review Bot | delivered | DEV-010, DEV-029, DEV-036 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-167.md) |
| DEV-168 | Feature: Cross-Repo Federation, API Contracts & Monorepo Boundaries | delivered | DEV-015, DEV-016 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-168.md) |
| DEV-169 | Feature: Architecture CI Quality Gate & GitHub Action | delivered | DEV-011 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-169.md) |
| DEV-170 | Feature: Engine Packaging, Self-Update & Cross-Platform Distribution | ported (open) | Agtoosa2 DEV-012, DEV-061; new DEV-170 Build-ready (issue #27) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-170.md) |
| DEV-171 | Feature: VS Code / Cursor Extension with In-Editor CodeLens | delivered | DEV-013, DEV-027 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-171.md) |
| DEV-172 | Feature: Runtime Observability Overlay — OTel Heatmaps & Blast Radius | delivered | DEV-017, DEV-018, DEV-030 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-172.md) |
| DEV-173 | Feature: Refactoring Engine — Cycle Decoupling, Dead Code & AST Patches | delivered | DEV-019, DEV-020, DEV-022, DEV-044, DEV-051 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-173.md) |
| DEV-174 | Feature: AI PR Repair Agent | delivered | DEV-031 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-174.md) |
| DEV-175 | Feature: Engine Benchmarking CI, Real Evidence & Held-Out Evaluation | delivered | DEV-032, DEV-045, DEV-046 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-175.md) |
| DEV-176 | Feature: Graph Analytics — Communities, Spectral, Curvature & Causal | delivered | DEV-048, DEV-052, DEV-054, DEV-055, DEV-059 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-176.md) |
| DEV-177 | Feature: Architecture Attestation (Compliance Proofs) | delivered | DEV-038 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-177.md) |
| DEV-178 | Feature: Contract-to-Code Synthesis (OpenAPI / gRPC / Clients) | delivered | DEV-039 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-178.md) |
| DEV-179 | Feature: Graph-Aware Onboarding, Guided Hints & Autopilot Governance | delivered | DEV-037, DEV-050, DEV-058, DEV-060 (delivered in this repo) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-179.md) |
| DEV-180 | Feature: Calm Conversational Start — Say Hi, Pick a Project, Then Work | ported | DEV-180 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-180.md) |
| DEV-181 | Feature: Lean Token Budget — Light First Start & Lean Context per Slice | ported | DEV-181 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-181.md) |
| DEV-182 | Feature: Role Agents & Per-Job Model Routing | ported | DEV-182 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-182.md) |
| DEV-183 | Feature: Token & Cost Usage Reporting by Model | ported | DEV-183 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-183.md) |
| DEV-184 | Feature: Right-Sized Testing — Tests Only When Needed or Asked | ported | DEV-184 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-184.md) |
| DEV-185 | Feature: Protect Framework Files — Maintenance Mode | ported | DEV-185 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-185.md) |
| DEV-186 | Feature: Isolated Test Home for Dogfood Copies | ported | DEV-186 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-186.md) |
| DEV-187 | Feature: One-Click Updates with Migrations & Post-Update Health Check | ported | DEV-187 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-187.md) |
| DEV-188 | Feature: Multi-Project Workspace — Adopt Apps & Propagate Updates | ported | DEV-188 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-188.md) |
| DEV-189 | Feature: Plan Integrity Checks — One Truth, Nothing Drops, Can't Drift | ported | DEV-189 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-189.md) |
| DEV-190 | Feature: Safe Tool Use, Secrets Scan & Undo for File-Writing Commands | ported | DEV-190 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-190.md) |
| DEV-191 | Feature: Connectors & Add-Ons Load Only When Needed | ported | DEV-191 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-191.md) |
| DEV-192 | Feature: Same Behaviour Across AI Tools (Codex, Cursor, Gemini) | ported | DEV-192 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-192.md) |
| DEV-193 | Feature: Stack-Aware Package Checks & Workspace Notes Placement | ported | DEV-193 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-193.md) |
| DEV-194 | Feature: Architecture Map Check for the Framework Itself | ported | DEV-194 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-194.md) |
| DEV-195 | Feature: Optional External Type-Safety Hook (JEV), Off by Default | ported | DEV-195 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-195.md) |
| DEV-196 | Chore: Keep-Awake Helper for Long Agent Runs | ported | DEV-196 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-196.md) |
| DEV-197 | Epic: Modernization Foundation (do first) | epic — carried by 199–201 | Modernization foundation | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/Master-Plan.md) |
| DEV-198 | Epic: Related Projects Intake | epic — carried by 202–224 | Related projects intake | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/Master-Plan.md) |
| DEV-199 | Feature: One Python CLI core — Bash and PowerShell become thin launchers | superseded | AgToosa v1.0.0 Python CLI core (no separate spec) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-199.md) |
| DEV-200 | Feature: Rules enforced by hooks, not prose — one guard layer for Claude, Cursor and Codex | delivered | DEV-200 (spec record) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/Master-Plan.md) |
| DEV-201 | Feature: Workflows as on-demand skills — shrink what loads up front | delivered | DEV-201 (spec record) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/Master-Plan.md) |
| DEV-202 | Feature: Interactive plan views — board, list, timeline and portfolio over the Master-Plan | ported | DEV-202 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-203 | Feature: Story dependencies with auto-scheduling and critical path | ported | DEV-203 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-204 | Feature: Capacity planning — people, working days and load vs estimates | ported | DEV-204 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-205 | Feature: AI plan copilot — risk, optimization and insight suggestions with accept/ignore | ported | DEV-205 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-206 | Feature: Enforced dependency freshness and vulnerability check across registries | ported | DEV-206 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-207 | Feature: Configurable code-structure guardrails with enforcement levels | ported | DEV-207 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-208 | Feature: Security validation at every stage with a compliance report | ported | DEV-208 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-209 | Feature: Stack detection that generates matching skills | ported | DEV-209 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-210 | Feature: Architecture-first scaffolding and pattern validation | ported | DEV-210 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-211 | Feature: Engineering skill library from AiToosa and DevToosa | ported | DEV-211 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-212 | Feature: Kiro platform adapter | ported | DEV-212 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-213 | Feature: Project constitution checked by every spec and plan | ported | DEV-213 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-214 | Feature: Deterministic skill routing with priorities, fallback and catalog governance | ported | DEV-214 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-215 | Feature: Spec quality gates — clarify, requirements checklist and cross-artifact analysis | ported | DEV-215 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-216 | Feature: User-global install — AgToosa available in every repo without per-repo files | ported | DEV-216 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-217 | Feature: Evidence decision core — four-state evidence, obligations and guarded completion | ported | DEV-217 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-218 | Feature: Stale-evidence tracking — reevaluate when inputs change | ported | DEV-218 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-219 | Feature: Decision-focused next step | ported | DEV-219 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-220 | Fix: Resolve defects Ag2sa reproduced in AgToosa and Agtoosa2 | delivered | DEV-220 (spec record) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/Master-Plan.md) |
| DEV-221 | Feature: Adaptive experience level | ported | DEV-221 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-222 | Feature: Out-of-repo mode — keep AgToosa state outside the code folder | ported | DEV-222 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-223 | Feature: Proposes, you approve — logged overrides of security and architecture concerns | ported | DEV-223 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |
| DEV-224 | Feature: Detect installed AI CLIs and install only their adapters | ported | DEV-224 (Done) | [source](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md) |

## Knowledge-engine source-story map

The legacy knowledge-engine specs (DEV-159 to DEV-179) list their Agtoosa2 source stories in their Context section. Those ids now name the delivered stories in this repo.

| Legacy ID | New-repo source stories |
|---|---|
| DEV-159 | DEV-001, DEV-002, DEV-008, DEV-040, DEV-041, DEV-042, DEV-043, DEV-057 |
| DEV-160 | DEV-002, DEV-009, DEV-024 |
| DEV-161 | DEV-003, DEV-014, DEV-053 |
| DEV-162 | DEV-004, DEV-009 |
| DEV-163 | DEV-006, DEV-025, DEV-026, DEV-040 |
| DEV-164 | DEV-007, DEV-035, DEV-047, DEV-049 |
| DEV-165 | DEV-005, DEV-021, DEV-023, DEV-028, DEV-034, DEV-056 |
| DEV-166 | DEV-033 |
| DEV-167 | DEV-010, DEV-029, DEV-036 |
| DEV-168 | DEV-015, DEV-016 |
| DEV-169 | DEV-011 |
| DEV-170 | DEV-012, DEV-061 |
| DEV-171 | DEV-013, DEV-027 |
| DEV-172 | DEV-017, DEV-018, DEV-030 |
| DEV-173 | DEV-019, DEV-020, DEV-022, DEV-044, DEV-051 |
| DEV-174 | DEV-031 |
| DEV-175 | DEV-032, DEV-045, DEV-046 |
| DEV-176 | DEV-048, DEV-052, DEV-054, DEV-055, DEV-059 |
| DEV-177 | DEV-038 |
| DEV-178 | DEV-039 |
| DEV-179 | DEV-037, DEV-050, DEV-058, DEV-060 |

## Epic and modernization status

- `DEV-157` (Knowledge Engine) is carried by legacy `DEV-159` to `DEV-179`, which map to the delivered Agtoosa2 source stories.
- `DEV-158` (Flight Control Fold-In) is carried by legacy `DEV-180` to `DEV-196`, ported under the same ids and Done.
- `DEV-197` (Modernization Foundation) is carried by legacy `DEV-199` to `DEV-201`: `DEV-199` is superseded by the AgToosa v1.0.0 Python core, and `DEV-200` and `DEV-201` are delivered.
- `DEV-198` (Related Projects Intake) is carried by legacy `DEV-202` to `DEV-224`, ported or delivered and Done.
- Legacy `DEV-199` has an explicit status of superseded by the AgToosa v1.0.0 Python CLI core; no separate story was needed.
Verified by tests/test_legacy_migration_ledger.py.
