"""Rust and Swift in the spec drift gate (DEV-342). Runs without any tree-sitter grammar.

Proof map:
- DEV-342 AC-1: test_ac1_unowned_rust_and_swift_files_block
- DEV-342 AC-2: test_ac2_test_and_build_folders_need_no_owner
- DEV-342 AC-3: test_ac3_rust_inline_module_and_attributes_prove
- DEV-342 AC-4: test_ac4_swift_xctest_and_test_macro_prove
- DEV-342 AC-5: test_ac5_citation_outside_test_code_is_not_proof, test_ac5_strings_and_nested_comments_do_not_end_a_test
- DEV-342 AC-6: test_ac6_removing_the_only_rust_test_loses_proof
- DEV-342 AC-7: test_ac7_junit_from_nextest_and_swift_test_fails_criteria
- DEV-342 AC-8: test_ac8_graph_links_inline_rust_and_swift_tests
- DEV-342 AC-9: test_ac9_python_projects_keep_their_verdicts
"""

import subprocess
from pathlib import Path

from agtoosa.workflow import proof_regions as pr
from agtoosa.workflow import spec_drift as drift

FIXTURES = Path(__file__).parent / "fixtures" / "junit"

SPEC = """# DEV-950: Adder

> **Status:** Build-ready

## 2. Acceptance Criteria

- **AC-1**: it adds
- **AC-2**: it subtracts

## 3. Tasks

- [ ] **Task 1**: Build `src/` and `Sources/`.
"""

LIB_RS = """pub fn add(a: i32, b: i32) -> i32 { a + b } // DEV-950 AC-2 is not proof here

#[cfg(test)]
mod tests {
    use super::*;

    // DEV-950 AC-1
    #[test]
    fn adds_two() {
        let s = "}}} {";
        assert_eq!(add(2, 2), 4);
    }
}
"""

SWIFT_TEST = """import XCTest
import Testing

final class AdderTests: XCTestCase {
    // DEV-950 AC-1
    func testAdd() { XCTAssertEqual(1 + 1, 2) }
}

@Test("adds two") func addsTwo() async throws {
    // DEV-950 AC-2
    #expect(1 + 1 == 2)
}
"""


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *argv], check=True,
                   capture_output=True)


def _repo(tmp_path: Path, files: dict) -> Path:
    (tmp_path / "docs" / "specs").mkdir(parents=True)
    (tmp_path / "docs" / "specs" / "spec-DEV-950-adder.md").write_text(SPEC, encoding="utf-8")
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def _proof(path: str, text: str):
    return drift.proof_pairs({path: text})


def test_ac1_unowned_rust_and_swift_files_block(tmp_path):
    # DEV-342 AC-1
    root = _repo(tmp_path, {})
    result = drift.run(root, files=["engine/core.rs", "App/View.swift", "engine/core.py"])
    assert result["unspecified"] == ["App/View.swift", "engine/core.py", "engine/core.rs"]
    messages = {f.path: f.message for f in result["findings"]}
    assert messages["engine/core.rs"] == messages["engine/core.py"].replace("engine/core.py", "engine/core.rs")


def test_ac2_test_and_build_folders_need_no_owner(tmp_path):
    # DEV-342 AC-2
    root = _repo(tmp_path, {})
    files = ["crates/a/tests/it.rs", "Tests/AppTests/T.swift", "AppUITests/U.swift", "target/debug/build.rs",
             ".build/checkouts/x.swift", "crates/a/target/gen.rs"]
    assert drift.run(root, files=files)["unspecified"] == []
    assert drift.is_code_unit("Sources/Tests.swift", []) and drift.is_code_unit("src/tests.rs", [])


def test_ac3_rust_inline_module_and_attributes_prove():
    # DEV-342 AC-3
    assert ("DEV-950", "AC-1") in _proof("src/lib.rs", LIB_RS)
    attrs = """fn helper() {}

/// DEV-950 AC-2
#[tokio::test]
async fn subtracts() { assert!(true) }

#[test]
fn plain() {
    // DEV-950 AC-1
}
"""
    pairs = _proof("tests/it.rs", attrs)
    assert ("DEV-950", "AC-2") in pairs and ("DEV-950", "AC-1") in pairs
    assert "adds_two" in pr.test_names("src/lib.rs", LIB_RS)


def test_ac4_swift_xctest_and_test_macro_prove():
    # DEV-342 AC-4
    pairs = _proof("Tests/AdderTests/AdderTests.swift", SWIFT_TEST)
    assert ("DEV-950", "AC-1") in pairs and ("DEV-950", "AC-2") in pairs
    assert {"testAdd", "addsTwo"} <= pr.test_names("Tests/AdderTests/AdderTests.swift", SWIFT_TEST)


def test_ac5_citation_outside_test_code_is_not_proof():
    # DEV-342 AC-5
    assert ("DEV-950", "AC-2") not in _proof("src/lib.rs", LIB_RS)
    swift = "// DEV-950 AC-2\nfunc add() -> Int { 2 }\n\nfunc testOne() { }\n"
    assert ("DEV-950", "AC-2") not in _proof("Sources/A.swift", swift)


def test_ac5_strings_and_nested_comments_do_not_end_a_test():
    # DEV-342 AC-5
    rust = """#[test]
fn tricky() {
    let raw = r#"} " }"#;
    let c = '}';
    /* outer /* inner } */ still } */
    fn inner<'a>(x: &'a str) -> &'a str { x }
    // DEV-950 AC-1
}
// DEV-950 AC-2
fn production() {}
"""
    pairs = _proof("src/lib.rs", rust)
    assert ("DEV-950", "AC-1") in pairs and ("DEV-950", "AC-2") not in pairs
    swift = '''func testIt() {
    let a = "}"
    let b = #"} "quoted" }"#
    let c = """
    }
    """
    /* a /* b } */ } */
    // DEV-950 AC-1
}
// DEV-950 AC-2
'''
    pairs = _proof("Tests/X.swift", swift)
    assert ("DEV-950", "AC-1") in pairs and ("DEV-950", "AC-2") not in pairs
    unclosed = "#[test]\nfn open() {\n    // DEV-950 AC-1\n"
    assert ("DEV-950", "AC-1") in _proof("src/lib.rs", unclosed)


def test_ac6_removing_the_only_rust_test_loses_proof(tmp_path):
    # DEV-342 AC-6
    root = _repo(tmp_path, {"src/lib.rs": LIB_RS, "Tests/AdderTests/AdderTests.swift": SWIFT_TEST})
    (root / "src" / "lib.rs").write_text("pub fn add(a: i32, b: i32) -> i32 { a + b }\n", encoding="utf-8")
    result = drift.run(root, base_ref="HEAD")
    lost = {(x["story"], x["criterion"]) for x in result["lost_proof"]}
    assert ("DEV-950", "AC-1") not in lost  # the Swift test still proves AC-1
    (root / "Tests" / "AdderTests" / "AdderTests.swift").unlink()
    lost = {(x["story"], x["criterion"]) for x in drift.run(root, base_ref="HEAD")["lost_proof"]}
    assert {("DEV-950", "AC-1"), ("DEV-950", "AC-2")} <= lost


def test_ac7_junit_from_nextest_and_swift_test_fails_criteria(tmp_path):
    # DEV-342 AC-7
    root = _repo(tmp_path, {"src/lib.rs": LIB_RS, "Tests/AdderTests/AdderTests.swift": SWIFT_TEST})
    texts = drift.native_test_texts(root)
    unmatched: list = []
    failed = drift.failing_test_files((FIXTURES / "cargo-nextest.xml").read_text(encoding="utf-8"), texts, unmatched)
    assert "src/lib.rs" in failed and unmatched == ["adder::removed::gone_test"]
    failed = drift.failing_test_files((FIXTURES / "swift-test.xml").read_text(encoding="utf-8"), texts, [])
    assert "Tests/AdderTests/AdderTests.swift" in failed
    (root / "src" / "lib.rs").write_text(LIB_RS + "\n", encoding="utf-8")
    result = drift.run(root, base_ref="HEAD", junit_path=str(FIXTURES / "cargo-nextest.xml"))
    assert result["unmatched_failures"] == ["adder::removed::gone_test"]
    assert any("gone_test" in line for line in drift.summary_lines(result))


def test_ac8_graph_links_inline_rust_and_swift_tests(tmp_path):
    # DEV-342 AC-8
    from agtoosa.graph import project_graph

    root = _repo(tmp_path, {"src/lib.rs": LIB_RS, "Tests/AdderTests/AdderTests.swift": SWIFT_TEST})
    nodes = [{"id": "story:DEV-950", "node_type": "story", "path": "docs/specs/spec-DEV-950-adder.md",
              "metadata": {"story_id": "DEV-950"}},
             {"id": "criterion:DEV-950:AC-1", "node_type": "criterion", "path": "docs/specs/spec-DEV-950-adder.md"},
             {"id": "criterion:DEV-950:AC-2", "node_type": "criterion", "path": "docs/specs/spec-DEV-950-adder.md"},
             {"id": "file:src/lib.rs", "node_type": "file", "path": "src/lib.rs"},
             {"id": "file:Tests/AdderTests/AdderTests.swift", "node_type": "file",
              "path": "Tests/AdderTests/AdderTests.swift"}]
    edges = {(e.source_id, e.target_id) for e in project_graph._spec_links(root, nodes)}
    assert ("file:src/lib.rs", "criterion:DEV-950:AC-1") in edges
    assert ("file:Tests/AdderTests/AdderTests.swift", "criterion:DEV-950:AC-2") in edges
    assert ("file:src/lib.rs", "criterion:DEV-950:AC-2") not in edges


def test_ac9_python_projects_keep_their_verdicts():
    # DEV-342 AC-9
    text = '"""Proves DEV-901 AC-1."""\n# DEV-902 AC-3\n'
    assert drift.proof_pairs({"tests/test_x.py": text}) == {("DEV-902", "AC-3"): {"tests/test_x.py"},
                                                             ("DEV-901", "AC-1"): {"tests/test_x.py"}}
    junit = '<testsuite><testcase classname="tests.test_x" name="test_a"><failure/></testcase></testsuite>'
    unmatched: list = []
    assert drift.failing_test_files(junit, {"tests/test_x.py": text}, unmatched) >= {"tests/test_x.py"}
    assert unmatched == [] and drift.failing_test_files(junit) == {"tests/test_x.py", "tests.py"}
