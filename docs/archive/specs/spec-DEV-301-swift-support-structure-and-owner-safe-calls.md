# DEV-301: Swift support: structure and owner-safe calls

> **Cycle:** DEV-301  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

Agtoosa has no Swift parser. A trial on a Swift app (545 files, about 91,000 lines) cannot start: `.swift` files get no types, functions or calls.

## 1. Goal Contract

- Outcome: On a Swift project, `graph build`, `explain` and `impact` show its types, functions and the calls that can be tied to their owner
- Success proof: Tests on new Swift fixtures, plus recorded counts from a local run on the trial app

## Decisions

- Parse with `tree-sitter-swift` (MIT), an optional part of the `grammars` extra. The core stays dependency-free.
- No regex fallback. Without the grammar, `.swift` files stay reported as `unsupported_language`.
- A call is linked only when its owner is known. A missing link is acceptable; a wrong link is not.

## Out of Scope

- Calls through variables or properties (`store.save()`), type inference and protocol dispatch
- Apple's compiler index (IndexStore, SourceKit)
- SwiftUI view relationships, Objective-C, Xcode project files and `Package.swift` target graphs
- Layer rules specific to Swift

## 2. Acceptance Criteria

- **AC-1**: With the grammar installed, classes, structs, enums, protocols and actors become type nodes with their kind, and nested types are qualified as `Outer.Inner`
- **AC-2**: Functions and initializers are named `Type.method` and owned by their type, including those declared in an `extension` in the same or another file; overloads stay distinct
- **AC-3**: For an extension of a type outside the project (for example `String`), the graph lists its methods as `String.method` and contains no type node for `String`
- **AC-4**: `import` lines become import nodes; comments and string literals create no symbols, imports or calls
- **AC-5**: Calls are linked for `self.m()`, bare `m()` naming a method of the enclosing type or a top-level function, `Type.m()` and `Type()`, only when exactly one target exists
- **AC-6**: A call through any other receiver creates no edge, even when only one function in the project has that name
- **AC-7**: Without the grammar, a build succeeds, `.swift` files are listed as `unsupported_language`, the message names the extra, and capabilities do not report a Swift backend
- **AC-8**: A file with syntax errors keeps the symbols that parsed and records the error lines
- **AC-9**: The quality evaluation has hand-labelled Swift development and held-out fixtures, including same-name and ghost-symbol cases, and still passes without the grammar
- **AC-10**: A local run on the trial app is recorded with counts only: files parsed, files with syntax errors, types, functions, linked calls and build time. A hand check of 30 linked calls finds no wrong target. No source from the app is committed.

## 3. Tasks

- [x] **Task 1.1**: Spike: check the grammar loads with the installed tree-sitter and count files with syntax errors on the trial app. Stop and report if more than 5% have errors.
- [x] **Task 1.2**: Types, nesting, functions, initializers, extensions and imports, with tests (AC-1 to AC-4, AC-8)
- [x] **Task 1.3**: Capability entry, `grammars` extra and unsupported behavior without the grammar (AC-7)
- [x] **Task 1.4**: Owner-safe calls, including targets in other files; Swift calls must not use the resolver's unique-name fallback (AC-5, AC-6)
- [x] **Task 1.5**: Gold fixtures, evaluation and docs in `docs/knowledge-coverage.md` (AC-9)
- [x] **Task 1.6**: Run on the trial app, hand check and record the counts (AC-10)

## 4. Dependencies

- `tree-sitter-swift` 0.7.4 or later (wheels for macOS, Linux and Windows)
- Builds on `agtoosa/parser/grammar_adapters.py` (DEV-065) and `agtoosa/parser/resolver.py`

## Approval

- 2026-12-23: approved by Navid (spec acc135fbcce8)
- 2026-12-23: approved by Navid (spec 3a3805a4e552)
- 2026-12-23: approved by Navid (spec 4731e5c55cca)

## Amendments

- 2026-12-23: add ownership for 5 changed files (after approval; needs re-approval)

## Files

- `agtoosa/parser/swift_parser.py`
- `agtoosa/parser/swift_linker.py`
- `agtoosa/parser/capabilities.py`
- `agtoosa/parser/grammar_adapters.py`
- `scripts/evaluate_graph_quality.py`
