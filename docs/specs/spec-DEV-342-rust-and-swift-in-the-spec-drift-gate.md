# DEV-342: Rust and Swift in the spec drift gate

> **Cycle:** DEV-342  
> **Status:** In progress  
> **Target version:** 0.0.7  
> **Type:** story  
> **Interview:** required  
> **Tracker:** [sky2464/Agtoosa#276](https://github.com/sky2464/Agtoosa/issues/276)

---

## Interview

### Found without asking

- The request is issue #276, opened by the collaborator farazchahili: "Spec drift ignores .rs and .swift files, and only finds proof in Python tests under tests/. Please treat both as code and count Rust (including inline) and Swift tests as proof."
- `CODE_SUFFIXES` in `agtoosa/workflow/spec_drift.py` lists `.py .js .ts .tsx .sh .css .html`, so a changed `.rs` or `.swift` file never needs an owner.
- `collect_inputs` reads proof only from `tests/**/*.py`, now and at the base ref. A Rust or Swift project can never prove a criterion, so any approved spec it edits is blocked.
- Rust unit tests usually sit inside the source file, in a `#[cfg(test)]` module. Swift packages keep tests in `Tests/`, and app projects often in a folder that ends in `Tests`.
- `agtoosa/graph/project_graph.py` and `agtoosa/workflow/studio_data.py` use the same proof functions for story-to-test links.
- A failed test in a JUnit report is matched to a file by turning the class name into a `.py` path, which never fits Rust or Swift.
- The tree-sitter grammars are optional, so the gate cannot depend on them.

### Assumptions

- **Assumptions accepted by the person:** "ok" (Navid, 2026-12-30, after Claude listed the main ones and asked for an OK or changes)
- A Rust or Swift project that already uses specs starts to see blocks for files no spec owns, the same as other languages. There is no warning period; `docs/spec-drift.json` can exempt folders.
- In a source file, only text inside test code counts as proof. A comment beside production code that names a criterion does not.
- Only the drift gate, the graph links and Studio change. `agtoosa qa run` and `agtoosa test` keep running Python tests only.
- Other languages, such as Go, Java and Kotlin, are not part of this story.

## 1. Goal Contract

- Outcome: The spec drift gate treats Rust and Swift files as code that needs an owning spec, and accepts Rust and Swift tests as proof of a criterion.
- Success proof: `python -m pytest tests/test_spec_drift_rust_swift.py -q` passes with a Rust and a Swift fixture project, without any grammar installed.

## 2. Acceptance Criteria

- **AC-1**: A changed `.rs` or `.swift` file that no approved spec owns blocks the change with the same message as a Python file.
- **AC-2**: Test files need no owner: `.rs` files under any `tests/` folder and `.swift` files under `Tests/` or a folder whose name ends in `Tests`. Build output in `target/` and `.build/` is ignored.
- **AC-3**: A Rust test is proof of a criterion when it cites the story and the criterion inside a test function, in the comments directly above it, or in a `#[cfg(test)]` module. This works in a `tests/` folder and inline in a source file, and for `#[test]` and attributes that end in `::test`.
- **AC-4**: A Swift test is proof of a criterion in the same way, for XCTest methods whose name starts with `test` and for functions marked `@Test`.
- **AC-5**: A citation outside test code in a `.rs` or `.swift` file is not proof. Braces inside strings, raw strings and comments, including nested comments, do not move the end of a test.
- **AC-6**: Removing the only Rust or Swift test that cited a criterion at the base ref reports that criterion as lost.
- **AC-7**: With `--junit`, a failed Rust or Swift test fails the criteria it proves, for reports from `cargo nextest` and `swift test`. A failed test that matches no file is named in the output instead of being ignored.
- **AC-8**: The graph's story-to-test links and Studio show the Rust and Swift proof.
- **AC-9**: Verdicts for projects without Rust or Swift files do not change, and nothing beyond the standard library is needed.

## 3. Tasks

- [x] **Task 1**: Do: write a small scanner that returns the test code of a Rust or Swift file, with its comments, from the text alone. Change only: `agtoosa/workflow/proof_regions.py`, `tests/test_spec_drift_rust_swift.py`. Leave alone: the tree-sitter parsers. Test: inline modules, async test attributes, XCTest, `@Test`, raw strings, nested comments, an unclosed brace. Done when: `python -m pytest tests/test_spec_drift_rust_swift.py -q` passes. (AC-3, AC-4, AC-5)
- [x] **Task 2**: Do: add the two suffixes, the test and build folders, and the new proof to the gate, now and at the base ref. Change only: `agtoosa/workflow/spec_drift.py`, `tests/test_spec_drift_rust_swift.py`. Leave alone: the proof rules and test folders for Python. Test: unowned file, proven, unproven and lost criteria in a temporary git repository. Done when: `python -m pytest tests/test_spec_drift_rust_swift.py tests/test_spec_drift.py -q` passes. (AC-1, AC-2, AC-6, AC-9)
- [x] **Task 3**: Do: match failed Rust and Swift tests from JUnit reports to their files. Change only: `agtoosa/workflow/spec_drift.py`, `tests/test_spec_drift_rust_swift.py`, `tests/fixtures/junit/`. Leave alone: matching of pytest reports. Test: one report made by each real tool, saved as a fixture, and a failed test with no file. Done when: `python -m pytest tests/test_spec_drift_rust_swift.py -q` passes. (AC-7)
- [x] **Task 4**: Do: use the same proof in the graph links and Studio. Change only: `agtoosa/graph/project_graph.py`, `agtoosa/workflow/studio_data.py`, `tests/test_spec_drift_rust_swift.py`. Leave alone: the edge types. Test: a story links to an inline Rust test and a Swift test. Done when: `python -m pytest tests/test_spec_drift_rust_swift.py tests/test_project_graph.py -q` passes. (AC-8)
- [x] **Task 5**: Do: document the languages, the test rules and how to exempt a folder. Change only: `docs/spec-drift.md`, `CHANGELOG.md`. Leave alone: other docs. Test: the examples in the page are the ones the tests use. Done when: `python -m pytest tests/test_spec_drift_rust_swift.py -q` passes. (AC-1, AC-2)
- [x] **Task 6**: Do: close the gaps found when the first version was checked against reports from the real `cargo nextest` and `swift test`: production code taken for a test, tests missed because of a closure, an array type or a string with code in it, equal test names in two crates, a root `Package.swift` that no spec could own, and scan time that grew with the square of the file. Change only: `agtoosa/workflow/proof_regions.py`, `agtoosa/workflow/spec_drift.py`, `agtoosa/graph/project_graph.py`, `agtoosa/parser/project_records.py`, `docs/spec-drift.md`, `tests/test_spec_drift_rust_swift.py`, `tests/fixtures/junit/`. Leave alone: the proof rules for Python. Test: one case per gap, and the saved reports of both tools. Done when: `python -m pytest tests/test_spec_drift_rust_swift.py tests/test_spec_drift.py tests/test_project_graph.py -q` passes. (AC-1, AC-3, AC-4, AC-5, AC-7, AC-8)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| source text -> gate verdict | Tampering: a comment in production code poses as proof | only citations inside test code count (AC-5) |
| all boundaries | Spoofing | not applicable: no identities or logins are added |
| all boundaries | Repudiation | the drift report names the test file behind each proven criterion |
| all boundaries | Information disclosure | only paths and criterion ids are reported, never file content |
| all boundaries | Denial of service | the existing 1 MB limit per file, and a scanner that reads each character once |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True |

## Observability

- The drift summary logs the proving files per criterion and any failed test it could not match.

## 4. Dependencies

- None.

## Evidence

- 2026-12-30 Task 1: `.venv/bin/python -m pytest tests/test_spec_drift_rust_swift.py tests/test_spec_drift.py tests/test_project_graph.py -q` passed (exit 0)
