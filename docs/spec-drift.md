# Spec-driven enforcement: the drift gate (DEV-279)

`agtoosa review --strict` (and `agtoosa ci review`, and the PR bot comment) now blocks a change when:

1. it touches a code unit that no **approved** spec owns, or
2. an approved criterion of an affected spec lost its proof, has a failing proving test, or has no proof at all in a spec the change edits.

If a project has no `docs/specs/spec-DEV-*.md` files, the gate does not run, unless the change itself archived a spec.

`agtoosa review` compares with `HEAD`, so it sees only uncommitted files. When the branch also has committed files that differ from the remote default branch, it says so on stderr without changing the verdict. Check the whole branch, as CI does, with `agtoosa ci review --base-ref origin/main`.

## Ownership

A spec owns the paths and directories it names in backticks inside its **Tasks**, **Evidence**, **Work packages** or **Files** sections (`agtoosa/review/` owns everything under it). Graph `implements`, `verifies` and `evidenced_by` edges from a story, criterion or task to a file also count, except the links `agtoosa graph build` reads from the specs themselves (DEV-310). Only specs with an approved status (build-ready, in progress, done, delivered, shipped, completed, verified) own code; planned, backlog, draft and amended specs do not.

### Archived specs

`agtoosa ship <DEV-id> --release` moves the spec to `docs/archive/specs/`. An archived spec owns code only in the change that archived it, so a story can ship in the same PR as its code. That includes a spec written and shipped in one branch. It still needs an approved status and a test for each criterion.

A review of uncommitted files (`agtoosa review`, the commit hook) also accepts a spec that this branch archived in an earlier commit, so a fix made after the release commit keeps its owner. The branch starts where it left `origin/HEAD`, `origin/main` or a local `main`; nothing is downloaded to find out.

A story that was already in the archive at the base ref owns nothing, even if the change edits or renames its file: new work on that code needs a spec in `docs/specs/`. Stories are matched by id. If git cannot read the base ref, no archived spec counts.

Code units are `.py .js .ts .tsx .sh .css .html .rs .swift` files. These never need an owner: `tests/`, `docs/`, `build/`, `dist/`, `vendor/`, `node_modules/`, `.venv/`, `.github/`, `*.egg-info/`, generated files (`*_pb2.py`, `*.min.js`, `*.generated.*`). Add more globs in `docs/spec-drift.json`:

```json
{"allowlist": ["scripts/generated/*"]}
```

## Proof

A test proves a criterion when one line cites both the story and the criterion (`# DEV-279 AC-2`), or when the file cites exactly one story and the criterion anywhere. A criterion is **lost** when it had proof at the base ref (`--diff`, default `HEAD`) and has none now. Pass `--junit results.xml` to `agtoosa review` or `agtoosa spec drift` so a failed proving test fails its criterion.

### Rust and Swift (DEV-342)

`.rs` and `.swift` files are code and need an owning spec, like Python. These need no owner: `.rs` files under any `tests/` folder (`crates/a/tests/it.rs`), `.swift` files under `Tests/` or a folder whose name ends in `Tests` (`Tests/AppTests/T.swift`, `AppUITests/U.swift`), and build output in `target/` and `.build/`. To exempt another folder, add it to `docs/spec-drift.json`, for example `{"allowlist": ["crates/bench/*"]}`.

Any Rust or Swift file can hold proof, but only its test code counts:

- Rust: a function marked `#[test]` or an attribute that ends in `::test` (`#[tokio::test]`), and a whole `#[cfg(test)]` module, so inline unit tests in `src/lib.rs` count. `#[cfg(all(test, ...))]` counts too.
- Swift: functions marked `@Test`, and XCTest methods: a method of a class or extension whose name starts with `test` and that takes no arguments (`func testAdd()`), in a test folder or in a file that imports XCTest. `func testConnection()` in an app class is not a test.
- The comments directly above a test belong to it (`// DEV-950 AC-1` above `#[test]`).

A citation beside production code, such as `pub fn add() {} // DEV-950 AC-2`, is not proof. Braces inside strings, raw strings (`r#"}"#`, `#"}"#`), character literals and nested comments do not end a test. The scanner reads the text alone, so no tree-sitter grammar is needed.

With `--junit`, failed cases from `cargo nextest` and `swift test --xunit-output` are matched to the file that defines the test: Rust by crate name (from `Cargo.toml`), module path and test name, Swift by module, type and test name. So a failed `it_works` in one crate does not fail another crate's `it_works`. As with Python, a failed test fails every criterion that only its file proves. `swift test` writes two reports, `results.xml` for XCTest and `results-swift-testing.xml` for `@Test`; check each one. A failed test that matches no file is named in the drift summary as `failed test matches no test file: ...`.

`agtoosa qa run` and `agtoosa test` still run Python tests only.

## Amendments

`agtoosa spec drift [--diff REF] [--junit FILE] [--json]` prints the drift summary and, for each unowned change, the nearest approved spec to amend (`agtoosa spec amend DEV-n --note ...`) or a new-spec command. It only prints; amending an approved spec still goes through the existing approval flow.

## Override

A documented override needs a recorded human decision: `agtoosa override propose AGT-SPEC_DRIFT <path-or-glob> "<reason>"`, then a person runs `agtoosa override approve <id>`. It expires (1 to 90 days) and is logged in `.agtoosa/overrides/log.jsonl`. The drift summary lists every override that covered a finding, with who approved it.
