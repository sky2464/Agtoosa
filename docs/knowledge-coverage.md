# Measured quality, cited answers and content coverage (EPIC-002)

## Measured evaluation (DEV-064)
`PYTHONPATH=. python scripts/evaluate_graph_quality.py [--json]` scores extraction against the hand-labelled
manifest `tests/fixtures/trusted_graph/gold.json`. Precision and recall come from real TP/FP/FN counts for
symbol nodes and directed typed edges, per family, with the gold totals as denominators. Empty or incomplete
manifests fail. All eleven current families (python, typescript, go, shell, rust, jvm, cpp, csharp, sql, dockerfile, prisma) have a labelled fixture, but each fixture is tiny and there is no separate development/held-out split, so this is a smoke corpus and not parity evidence (see "Full-scope gold corpora" below for the DEV-276 development and held-out partitions).
Known gaps are reported, not hidden. Comment and string ghosts are extracted by TypeScript and SQL; Rust, Java, C++ and C# methods are not qualified by their class (precision and recall both drop); Prisma enums and relations are missed. Also: TypeScript extracts symbols from a string and a comment, TS methods and Go
receiver methods are missed, and the `GetStatus` query resolves to one candidate instead of three. Floors in the
manifest fail the run if a measured value regresses.

## Index retention (DEV-066)
A file whose parser raises keeps its previous nodes, edges and fingerprint, is listed in `parse_failures`, and is
retried on the next run. Tests cover injected failure, manual records through clean rebuilds, and incremental
versus clean equality across a mutation sequence.
Each incremental run publishes removals, new nodes/edges, fingerprints, run metadata and cross-file
resolution in a single transaction (`GraphStore.publish_index_run`), so a failure rolls back to the previous
complete snapshot and concurrent readers never see a mixed one (tested with threaded readers). A changed
parser set, `ParserEngine.PARSER_VERSION` or path-alias configuration re-indexes files whose bytes are unchanged.

## Content readers (DEV-067)
`agtoosa content FILE [--json]` reads Markdown/text (line citations, repeated headings get distinct ids) and
docx, xlsx and pptx (paragraph, cell and slide citations) with the standard library. DOCTYPE/entity XML, oversized
archives and bad zips are errors. PDF, image and audio return `unsupported`; nothing is sent over the network.
Exit code 0 only for a complete read.

## Cited investigation (DEV-068)
`agtoosa investigate QUESTION... [--json]` retrieves graph nodes lexically and returns citations bound to the
latest snapshot. Ambiguous names, unresolved links, unexamined files and missing snapshots turn the status to
`uncertain`; no match is `unknown`. Impact-style questions add directed paths. It does not claim causation.

### Contradictions, retrieval variants and bound outputs (DEV-273)
- `investigate` reports a contradiction only with two cited sources: a symbol defined in two files, or documentation whose `name(args)` disagrees with the code's arguments. Each source carries a citation.
- Retrieval variants are separate in `agtoosa/graph/retrieval.py`: `lexical` (FTS), `hashed` (feature hashing, not a learned model) and `semantic` (optional embedder, reported `unavailable` when none is configured).
- Held-out scores on `tests/fixtures/retrieval_heldout/questions.json` (5 questions, 5 nodes, k=3, written once and not tuned): lexical precision 0.40 / recall 0.40; hashed precision 0.33 / recall 1.00; semantic unavailable (no learned provider in CI). The set is tiny and written by the same author, so these are a regression check, not parity evidence.
- Answers, wiki pages and context packs carry the snapshot id (`.agtoosa/outputs.json` binds each to its source paths); the watcher refreshes only outputs citing a changed path, and an output that cannot be refreshed is marked stale so consumers inspect the cited sources.
- CLI, MCP (`agtoosa_investigate`), Studio (`/api/investigate`) and the extension (`agtoosa.investigate`) render one `surface` block: snapshot, freshness, coverage, citations (parity test).
- Check and repair suggestions are `proposed` with no evidence and become `verified` only after their own check ran and exited 0 (`agtoosa/workflow/verified_actions.py`). Static relationships are labelled `static_relationship` and never causal.

### Content coverage closure (DEV-274)
- PDF results always state their limits (text layer only, page cap, no decryption); a missing `pypdf` returns `unsupported`.
- OCR and transcription results record `provenance: adapter/provider/model/prompt-version`, cite regions (`#region=x,y,w,h`) or times (`#t=a-b`) and are cached under sha256(content) plus adapter, provider, model and prompt version (`.agtoosa/cache/content`). A non-local provider is refused unless the semantic gateway config enables egress for it.
- `agtoosa/parser/multimodal/url_fetch.py` allows only http(s) without credentials, local or private hosts, re-validates every redirect (max 3), caps bodies at 500 KB and reports truncation. Nodes carry `content_status` (`fetched`, `metadata_only`, `error`) and `complete`; error placeholders never count as content. `agtoosa ingest` refuses paths outside the workspace.
- Tests prove a full offline run (build, content on every format, investigate, ledger) opens no socket, and that error, unsupported and truncated reads are never complete.
- `agtoosa/graph/migration.py` backs the old database up first, then carries manual records and `user.`/`config.` metadata into a new one. Clean rebuilds keep manual records already (DEV-042).
- Not verified: the OCR and audio adapters against real tesseract or Whisper runs (tests use fakes); video is unsupported.

## Capability ledger (DEV-069)
`agtoosa ledger [--json]` lists each language and content format as implementation-present, limited, planned or
measured, with scored numbers where a gold corpus exists. The paired comparison with another tool is `pending`
until a run is recorded, and a full-scope parity claim is reported as not allowed.

## Not done
OCR/audio verification on real files, larger and independently authored corpora, held-out gold for the other eight families, learned semantic retrieval and paired retrieval, answer and citation runs (node and edge runs are recorded in `docs/evidence/paired-runs.json`). No published tree-sitter Prisma grammar is available, so Prisma uses its dedicated specialized parser, declared as `specialized / specialized`.

## Optional adapters (PDF, OCR, audio)

Install only what you need: the `pdf`, `ocr` (also needs the `tesseract` binary), `audio` or `grammars` (tree-sitter, optional grammar-backed parsers) extra. Agtoosa is published on GitHub only, so name the source, for example `uv tool install --force "agtoosa[grammars,pdf] @ git+https://github.com/sky2464/Agtoosa.git"` (`pipx install --force` takes the same text). `agtoosa content --adapters` reports what is importable right now and prints the command that fits your install. `agtoosa update` keeps the extras you have. Without an adapter, `agtoosa content` returns `unsupported` and names the extra. Scanned PDF pages with no text layer are reported `partial`, audio reports `unsupported` until the Whisper `tiny` model is already cached locally (it is never downloaded implicitly), and OCR/transcription output is labelled as machine-generated. The PDF path is exercised by a test against pypdf; the OCR and audio adapters are written but not verified against real files in CI (no tesseract or Whisper model there).

## Swift (DEV-301)
With `agtoosa[grammars]` Swift classes, structs, enums, protocols and actors become type nodes (nested ones as
`Outer.Inner`), functions and initializers are `Type.method` including those in extensions, and `import` lines
become import nodes. There is no regex fallback: without `tree-sitter-swift`, `.swift` files are reported as
`unsupported_language` and `graph build` names the extra.

A call is linked only when its owner is visible in the syntax (`self.m()`, `m()` in the same type or a top-level
function, `Type.m()`, `Type()`), the argument labels fit and exactly one target exists. **Not linked:** calls
through variables or properties (`store.save()`), inherited and protocol members, and ambiguous overloads. An
empty caller or impact list therefore does not prove nothing depends on a symbol. SwiftUI view relationships,
Objective-C, Xcode project files and compiler-index data are not read.

The Swift fixtures are tiny and written by the parser's author, so their scores are a regression check, not an
accuracy claim. They are skipped when the grammar is not installed.

## Held-out partition
`tests/fixtures/heldout_graph/` holds fixtures and gold labels (python, typescript, go) written after the development corpus, with a content pin in `heldout.lock`. Parsers are never to be tuned against them; run `python scripts/evaluate_graph_quality.py --heldout`. Measured: python nodes 1.0/1.0, python edges P 0.87; TypeScript class methods are missed (recall 0.5); Go receiver methods are unqualified (P/R 0.6). These match the gaps found on the development corpus, which is the point of a held-out check. The same author wrote both splits, so independence is limited, and three families with 17 gold nodes is small. `agtoosa ledger` shows held-out numbers beside the development numbers.

## Grammar-backed Go (DEV-065, first adapter)
With `agtoosa[grammars]` Go is parsed by tree-sitter: receiver methods become `Type.Method`, owned by their type. Measured with the grammar installed: Go nodes and edges P/R 1.0 on both the development and held-out fixtures (regex fallback: 0.6). Without the grammar the regex parser runs and the numbers stay at 0.6, so the committed floors are the regex floors. `agtoosa ledger` reports `tree_sitter / grammar_backed` only when the grammar is importable. CI runs the suite twice, with and without the grammar. Other languages still use regex or stdlib parsers.

## Grammar-backed JavaScript and TypeScript
With `agtoosa[grammars]` classes, methods (`Class.method`, owned by the class), functions and function-valued consts come from tree-sitter, so comments and string literals can no longer create symbols and nested functions are owned by their enclosing function. Measured with grammars installed: TypeScript nodes and edges P/R 1.0 on the development corpus (6 nodes, 6 edges) and the held-out corpus (4/4). Regex fallback: dev precision 0.66, held-out recall 0.5. A nested-function edge was added to the development gold after the fact, so the dev number is tuned and the held-out number is the one to trust. Imports, Express/NestJS framework semantics and call edges still use the regex extractors in both modes.

With the JS/TS grammars installed the tree now also supplies: imports (comments and strings never create them; `import type` and `export ... from` included), dynamic `require(expr)`/`import(expr)` as unresolved `<dynamic>` imports plus `dynamic_import_lines` on the file node, syntax-error lines (`syntax_error_lines` on the file node, and the rest of the file is still extracted), and call edges from named functions to bare-name calls (`f()`) and `this.m()` calls declared in the same class. `obj.m()` calls are not emitted because the receiver type is unknown and name matching produced false edges and cycles. Calls made inside anonymous callbacks or handlers are tagged `deferred` and are ignored by cycle detection so `setTimeout(() => a())` does not create a false cycle. Bare-name calls resolve by name like the Python parser, so they inherit its name-collision limits. Gold labels for calls and imports do not exist yet, so these edges are tested but not scored.

## Grammar-backed Rust, Java, C# and C++
With `agtoosa[grammars]`, classes/structs/traits/interfaces and methods (`Type.method`) come from tree-sitter for Rust (`impl` blocks qualify methods by their type), Java, C# and C++ (out-of-class `Type::method` definitions qualify too). Nested types are owned by their outer type. Overloaded methods keep distinct ids (`Type.method#2`, metadata `overload`). Comments and string literals cannot create symbols. Imports stay regex.

Measured with grammars, held-out corpus (now seven families, 40 gold nodes): rust nodes/edges R 0.86, jvm, csharp and cpp 1.0. The one miss is a Rust trait method signature (`trait Priced { fn price(&self); }`), which the adapter does not extract; I left it unfixed because fixing it after seeing the held-out result would tune on the held-out set. Regex fallback on the same corpus: P/R roughly 0.3 to 0.75 (floors are set to those values). Development corpus with grammars: 1.0 for all four, which is tuned.

## Grammar-backed Kotlin
With `tree-sitter-kotlin` installed, Kotlin classes, interfaces, objects, nested types and functions come from the grammar: methods are qualified as `Type.name`, companion-object methods stay owned by the enclosing class, and comments/strings cannot create symbols. Imports and unresolved inheritance edges stay with the regex extractor. The `jvm` family reports `tree_sitter / grammar_backed` only when both Java and Kotlin grammars import; with just one it reports partial coverage (`java=tree_sitter` or `kotlin=tree_sitter`) and keeps the limited-fallback tier. Unit fixtures cover the Kotlin adapter; no Kotlin held-out gold row exists yet, so the jvm held-out metrics still measure Java only.

## Grammar-backed shell
With `agtoosa[grammars]`, shell functions come from `tree-sitter-bash`, covering both `name() { ... }`
and `function name { ... }`. Comments and string literals cannot create symbols; `source`/`.` imports
stay with the regex extractor. Measured held-out shell nodes/edges R 1.0 with the grammar (regex
fallback: R 0.67, missing `function restore { ... }`), so the committed floors stay at the regex
values. Dynamic variable expansion in source paths (`$DIR/lib.sh`) is still unresolved.

## Grammar-backed SQL and Dockerfile
With `agtoosa[grammars]`, `tree-sitter-sql` supplies `CREATE TABLE`, `CREATE VIEW`/`CREATE MATERIALIZED VIEW`
objects (kind and schema metadata) and `REFERENCES` edges; comments and string literals cannot create objects and
malformed DDL keeps extracting the rest. `tree-sitter-dockerfile` supplies `FROM` base-image imports and build-stage
classes; comments, `RUN` strings and `ARG` values cannot create stages. Both fall back to the regex parsers when the
grammar is absent and report `regex_fallback / limited_fallback` until it is importable. Grammar parse errors are
recorded as `syntax_error_lines` on the file node.

## Specialized Prisma parser
No tree-sitter Prisma grammar exists, so `PrismaSchemaParser` uses a dedicated tokenizer that blanks comments and
string literals while preserving offsets, brace-matches `model`/`enum` blocks, and collects `@relation` targets
including attributes wrapped onto following lines. It reports `specialized / specialized` rather than claiming a
grammar backend.

## Live capability reporting
`agtoosa graph capabilities --json` and `CAPABILITY_REGISTRY.get_summary()` report the backend and tier selected
right now, per-family grammar modules with their installed versions, and missing grammars as absent. The parser
signature includes installed grammar versions, so upgrading or installing a grammar invalidates cached fingerprints.

## SQL, Prisma and held-out coverage of all eleven families
SQL comments and string literals no longer create tables or views (fixed on the development corpus, then confirmed on an unseen held-out fixture), and Prisma now reports enums, ignores commented models, and its model-to-model `@relation` edges are scored (the evaluator attributes edges by their source node's path, because Prisma table ids carry no path). The held-out corpus now has one fixture for each of the eleven families. Measured held-out gaps left unfixed on purpose: shell `function name {` without parentheses on the regex path (recall 0.67, fixed when `tree-sitter-bash` is installed) and Rust trait method signatures. Python uses `ast`; Prisma uses its specialized parser; every other code family has an optional grammar adapter with an explicitly labelled regex fallback.

## Full-scope gold corpora (DEV-276)
`tests/fixtures/gold_corpora/dev` and `tests/fixtures/gold_corpora/heldout` each hold a `gold.json` and one
hand-written fixture set for all eleven current families. Every family has a negative (ghost-symbol) case and an
ambiguity case in each partition. Labels were written from the fixture source before any parser run. The two
partitions share no file names or symbols, and `heldout.lock` pins the held-out content. A test fails if
held-out paths appear anywhere in `agtoosa/` or other tests.

`python scripts/evaluate_graph_quality.py` now prints the full-scope result first (per family and partition:
TP/FP/FN, precision, recall, gold denominators and unsupported cases) and the old smoke suites after it,
labelled as limited scope. The two are never merged. A family missing either partition, a partition without a
ghost or ambiguity case, or a wrong concrete answer on an ambiguity case fails the full-scope gate.

Measured with `agtoosa[grammars]` installed: node and edge precision and recall are 1.0 for all families on both
partitions. Without grammars the regex floors apply (TypeScript, JVM, C#, Rust, C++ and Go
fall to roughly 0.5 to 0.75). Prisma ambiguity is a declared unsupported case: table ids carry no path, so the
same model name in two files is one node. Because the author labelled both partitions and the grammar
adapters were tuned on the earlier smoke corpora, 1.0 here is a regression check, not parity evidence.

### DEV-319: direct tests for three shared guards (2026-12-25)

`tests/test_untested_guards.py` adds direct success and failure tests for `sync_safely`, `require_human` and
`open_store`. No code changed. The graph-quality evaluation output was byte-identical before and after the change.
Still unverified: `require_human` is tested with patched TTY objects, not a real terminal or pseudo-terminal, and
`tests/conftest.py` replaces `caller_identity` for every other test, so only tests that restore the real function
exercise the identity check.

## DEV-320 to DEV-324 (2026-12-25)

- Grammars: `grammar_adapters.parse_declarations` extracts functions, classes and imports for Go, Rust, Java, Kotlin, C, C++, C#, Ruby, PHP and Scala when the grammar imports, and `grammar_availability()` reports `unavailable` otherwise. Tested on one small sample per language; no held-out gold rows exist for C, Ruby, PHP or Scala, so they are not measured.
- Indexing (DEV-345): `.rb`, `.php` and `.scala` files go through that extraction during `agtoosa graph build`. Without the grammar Ruby falls back to regex, and PHP and Scala record only the file and report `unavailable`. Calls are not linked in these three languages.
- Mixins: `mixes_in` edges for Python `*Mixin` bases, Ruby `include`/`extend`/`prepend` and JS `Object.assign(X.prototype, ...)`. Not scored in the gold corpus.
- Retrieval benchmark (stdlib BM25, seed 42): LoCoMo recall@10 0.4986 (n=300, turn level), LongMemEval-S recall@10 0.965 (n=50, session level). See BENCHMARKS.md. QA accuracy is not measured, and no comparison with other tools is claimed.
- Media: video and new audio formats are tested with a fake transcriber and ffmpeg runner; no real transcription quality is measured.
