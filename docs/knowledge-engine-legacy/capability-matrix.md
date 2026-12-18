# Native Knowledge Engine — Capability Matrix

> **Baseline date:** 2026-10-03
> **Reference snapshot:** the reference tool open-source `v8` at commit `0b60d47e6cd9338c51143f39f35b6c45c8453385`, read 2026-10-02.
> **Reference:** [Pinned README](https://github.com/the reference tool-Labs/reftool/blob/0b60d47e6cd9338c51143f39f35b6c45c8453385/README.md).
> **Current AgToosa implementation coverage:** none of the engine capabilities below is implemented or acceptance-tested.
> **Parity definition:** functional outcomes on the listed inputs through AgToosa's own commands and supported target set. No the reference tool dependency, copied engine, identical CLI flags, matching community partitions, third-party benchmark transfer or commercial-platform parity.

## Capability-to-Command-to-Evidence Map

Every row is **Planned**. The evidence IDs resolve to the named stage test plan under `docs/archived/testplans/`; a mapped test is not a passing test.

| Reference capability | AgToosa command / integration | Stage / story | Supported inputs / scope | Acceptance IDs |
|----------------------|--------------------------------|---------------|--------------------------|----------------|
| Local deterministic AST extraction | graph [path] / build | 1 / DEV-156 | Bash, PowerShell, Python, JS/JSX, TS/TSX; no model calls | NG1-002, NG1-003, NG1-004 |
| Relationship provenance/uncertainty | build, query, explain | 1–2 / DEV-156/157 | Source ranges, fingerprints, method/version, EXTRACTED/INFERRED/AMBIGUOUS | NG1-004, NG1-005, NG2-003 |
| Persistent queryable graph | query, export json | 1 / DEV-156 | SQLite/FTS5 snapshots, directed typed parallel edges | NG1-004, NG1-005 |
| Cross-file imports/calls/inheritance | build/update, explain | 2 / DEV-157 | Qualified references, explicit imports, unresolved/dynamic candidates | NG2-001, NG2-003, NG2-004 |
| Incremental update and cache reuse | graph [path] | 2 / DEV-157 | Changed/deleted/renamed/config/extractor/branch/dirty sources | NG2-001, NG2-002 |
| Query, explanation, directed path | query, explain, path | 1–2 / DEV-156/157 | Bounded retrieval, ambiguity/no-match, original edge direction | NG1-005, NG2-004, NG2-005 |
| Dependency impact and snapshot comparison | impact; review integration | 2–3 / DEV-157/158 | Reverse dependencies and cited reason chains; incomplete coverage warnings | NG2-006, NG3-004 |
| Comments/docstrings/rationale and document refs | build; semantic batches; report | 3–4 / DEV-158/159 | Explicit Markdown/comment references plus assistant-enriched rationale | NG3-001, NG3-002, NG4-001–004 |
| Active-assistant semantic extraction | graph semantic batch/ingestion workflow | 4 / DEV-159 | Bounded source content under active host data policy | NG4-001–005, NG4-007 |
| Headless/local inference | explicitly configured provider path | 4 / DEV-159 | Local/OpenAI-compatible initial adapters; shared batch contract | NG4-006, NG4-008 |
| Communities and centrality hubs | report, view | 5 / DEV-160 | Recorded seeded NetworkX analysis; directed topology retained | NG5-001, NG5-002 |
| Cross-community/surprising connections and questions | report | 5 / DEV-160 | Ranked, cited graph relationships and suggested questions | NG5-001, NG5-002 |
| Offline interactive HTML graph | view | 5 / DEV-160 | Bundled Cytoscape.js; search/filter/source detail; no CDN | NG5-003, NG5-004, NG5-008 |
| Architecture and Mermaid call-flow HTML | export callflow-html; report | 5 / DEV-160 | Bounded diagram sections; unresolved paths labeled | NG5-007, NG5-008 |
| Markdown wiki and Obsidian vault | export markdown / obsidian | 5 / DEV-160 | Collision-safe entity pages, backlinks and citations | NG5-005 |
| JSON, SVG, GraphML, Cypher | export <format> | 1,5 / DEV-156/160 | Identity/direction/types/provenance; explicit format loss | NG1-005, NG5-006 |
| Expanded language support | build; status capabilities | 6 / DEV-161 | Fixture-gated language families in the table below | NG6-001–005, NG6-007, NG6-008 |
| Manifests, SQL, Terraform/config/MCP structure | build; status capabilities | 6 / DEV-161 | Declared packages/schema/local modules/env requirement names; no execution | NG6-006–008 |
| Documents with linked graph content | add <document>; semantic batches | 3,4,7 / DEV-158/159/162 | MD/MDX/QMD/HTML/TXT/RST/YAML/YML; explicit links and semantic sections | NG3-001, NG4-001–005, NG7-007 |
| PDF and Office | add <file> | 7 / DEV-162 | PDF/DOCX/XLSX; PPTX is an AgToosa extension; original location citations | NG7-001, NG7-007 |
| Images | add <image> | 7 / DEV-162 | PNG/JPEG/WebP/GIF, active-assistant interpretation and fingerprint binding | NG7-002 |
| Local video/audio transcription | add <media> | 7 / DEV-162 | MP4/MOV/MP3/WAV and declared codecs; local transcription/timestamps | NG7-003, NG7-007 |
| YouTube and bounded URL ingestion | add <url> | 7 / DEV-162 | Explicit HTTP(S)/media source; redirect/DNS/bounds checks | NG7-004, NG7-008 |
| Live PostgreSQL schema | add postgres <source-id> | 7 / DEV-162 | Explicit allowed schemas/metadata; no row data | NG7-005 |
| Google Workspace | add google-workspace <source-id> | 7 / DEV-162 | Authorized Docs/Sheets/Slides exports; shortcut/version/source mapping | NG7-006 |
| File watching | watch | 8 / DEV-163 | Explicit local watcher, debounce and safe publication | NG8-001 |
| Commit/checkout hooks | hooks install / uninstall | 8 / DEV-163 | Composable Git hooks, configured hooksPath, independent worktrees | NG8-002 |
| Read-only MCP access | serve (stdio default) | 8 / DEV-163 | Allowed snapshot query/entity/neighbors/path/impact/status tools | NG8-003 |
| Shared HTTP MCP | serve --transport http | 8 / DEV-163 | Explicit auth/project allowlist; loopback default; no write APIs | NG8-004 |
| Graph import and merge | workspace import / merge | 8 / DEV-163 | Validated portable snapshots with retained/qualified provenance | NG8-006 |
| Multi-project graph access | workspace register / query | 8 / DEV-163 | Explicit registered project allowlist; no sibling discovery | NG8-005 |
| Neo4j/FalkorDB publishing | export cypher; workspace publish <target> | 5,8 / DEV-160/163 | Separate explicit configured publishing; local SQLite remains canonical | NG5-006, NG8-007 |
| PR dashboard, worktree mapping and impact | prs; prs impact / worktrees | 9 / DEV-164 | Read-only repository metadata/diffs, independent base/head snapshots | NG9-001, NG9-002 |
| PR queue triage and overlap/conflict risk | prs triage / conflicts | 9 / DEV-164 | Cited impact/CI/review facts; optional explicit inference; uncertainty retained | NG9-003, NG9-004 |
| Explicit query outcomes and reflection | remember, reflect | 9 / DEV-164 | User-recorded useful/incorrect outcomes; derived cited lessons | NG9-005, NG9-006 |
| Source-change invalidation of learning | reflect; query freshness | 9 / DEV-164 | Fingerprint-bound lessons removed/staled on source/outcome change | NG9-007, NG9-008 |
| Always-on assistant consultation | init/spec/build/review/debug/status/ship | 1,3 / DEV-156/158 | Automatic init setup, phase-boundary retrieval, host read-only guards | NG1-001, NG3-004–007 |

## Frozen Language/Input Families

The pinned reference README enumerates these families/extensions. Exact extractor claims require fixture evidence for symbols, imports, calls and inheritance where meaningful; extension coverage alone does not prove resolution coverage. Optional grammars and parser fallbacks disclose their limitations.

| Family | Frozen reference inputs | AgToosa stage | Acceptance IDs |
|--------|-------------------------|---------------|----------------|
| Initial code | .py; .js .jsx .mjs; .ts .mts .cts .tsx; .sh .bash; .ps1 .psm1 .psd1 | 1 | NG1-002 |
| C/C++ and derivatives | .c .cpp .cc .cxx .h .hpp .cu .cuh .metal | 6 | NG6-002 |
| Other systems/hardware | .go .rs .zig .v .sv .svh | 6 | NG6-002 |
| JVM | .java .kt .kts .scala .groovy .gradle | 6 | NG6-003 |
| .NET code/project/view metadata | .cs; .sln .slnx .csproj .fsproj .vbproj .xaml .razor .cshtml | 6 | NG6-003 |
| Ruby/PHP/mobile | .rb .php .swift .m .mm .dart | 6 | NG6-004 |
| Lua/Elixir/Julia | .lua .luau .toc .ex .exs .jl | 6 | NG6-004 |
| Fortran | .f .f90 .f95 .f03 .f08 | 6 | NG6-004 |
| Pascal/Delphi/Lazarus | .pas .pp .dpr .dpk .lpr .inc .dfm .lfm .lpk | 6 | NG6-004 |
| OCaml/Common Lisp | .ml .mli; .lisp .cl .lsp .asd | 6 | NG6-004 |
| Salesforce Apex | .cls .trigger; declared SOQL/DML relationships, parser limits explicit | 6 | NG6-004 |
| DreamMaker | .dm .dme .dmi .dmm .dmf; declare non-code asset limitations | 6 | NG6-004 |
| Robot Framework | .robot .resource; suites/tests/keywords/resource/library references | 6 | NG6-004 |
| Component frameworks | .vue .svelte .astro and embedded JS/TS | 6 | NG6-005 |
| Schemas/config/manifests | .sql .json .tf .tfvars .hcl; pyproject.toml/go.mod/pom.xml/apm.yml and MCP config JSON | 6 | NG6-006 |
| Text/document | .md .mdx .qmd .html .txt .rst .yaml .yml; Markdown links/wikilinks | 3–4 | NG3-001, NG4-001–005 |
| External/document/media | .pdf .docx .xlsx .gdoc .gsheet .gslides .png .jpg .webp .gif .mp4 .mov .mp3 .wav; explicit URLs/PostgreSQL | 7 | NG7-001–008 |

AgToosa additionally proposes package.json and PPTX ingestion. These are extensions to the frozen reference baseline, not evidence of reference parity.

## Boundaries and Completion Policy

- This matrix freezes the cited open-source capability surface. New reference releases require a new dated matrix revision and explicit stage scope review; they do not silently expand approved work.
- the reference tool's commercial/enterprise service, platform count, vendor-specific headless API flags/model catalogs and published benchmark figures are outside this functional parity baseline. Provider primitives are active-assistant analysis plus explicitly configured local/OpenAI-compatible adapters, with an extensible first-party interface.
- Algorithm choice can differ: AgToosa's seeded Louvain community outcomes must be measured; no claim of identical Leiden communities or the reference tool heuristics.
- A row becomes Implemented only with reviewed source and fixture evidence; Verified additionally requires its acceptance evidence, supported-platform conditions and citation checks. Complete parity requires every in-scope row to be Verified, with limitations recorded; planned rows cannot count.
- Preserve relative paths and snapshot/provenance when exporting or merging. Imported relationships and generated lessons remain derived and cannot establish approval or delivery proof.
- Install command inventory becomes 21 across six governed targets only after DEV-156 implementation. Static target presence and actual host recognition are separate evidence classes.
