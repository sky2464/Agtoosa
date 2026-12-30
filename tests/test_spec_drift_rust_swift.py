"""Rust and Swift in the spec drift gate (DEV-342). Runs without any tree-sitter grammar.

Proof map:
- DEV-342 AC-1: test_ac1_unowned_rust_and_swift_files_block
- DEV-342 AC-1: test_ac1_a_root_manifest_can_be_owned
- DEV-342 AC-2: test_ac2_test_and_build_folders_need_no_owner
- DEV-342 AC-3: test_ac3_test_code_is_found_in_less_common_forms
- DEV-342 AC-5: test_ac5_production_code_that_looks_like_a_test_is_not_proof, test_ac5_scanning_time_grows_with_the_file
- DEV-342 AC-7: test_ac7_a_failed_test_is_matched_in_its_own_crate, test_ac7_a_known_test_is_never_called_unmatched
- DEV-342 AC-3: test_ac3_rust_inline_module_and_attributes_prove
- DEV-342 AC-4: test_ac4_swift_xctest_and_test_macro_prove
- DEV-342 AC-5: test_ac5_citation_outside_test_code_is_not_proof, test_ac5_strings_and_nested_comments_do_not_end_a_test
- DEV-342 AC-6: test_ac6_removing_the_only_rust_test_loses_proof
- DEV-342 AC-7: test_ac7_junit_from_nextest_and_swift_test_fails_criteria
- DEV-342 AC-8: test_ac8_graph_links_inline_rust_and_swift_tests
- DEV-342 AC-9: test_ac9_python_projects_keep_their_verdicts
"""

import subprocess
import time
from pathlib import Path

import pytest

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


def test_ac1_a_root_manifest_can_be_owned():
    # DEV-342 AC-1: every Swift package has Package.swift at its root
    assert drift.owner_patterns("## 3. Tasks\n\n- [ ] Change `Package.swift` and `build.rs`.\n") == ["Package.swift", "build.rs"]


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
    assert pr.read_tests("src/lib.rs", LIB_RS).cases == [(("tests",), "adds_two")]


@pytest.mark.parametrize("path, text", [
    ("src/lib.rs", "#[cfg(all(test, unix))]\nmod tests {\n    // DEV-950 AC-1\n}\n"),
    ("src/lib.rs", "#[test]\nfn a() -> Result<[u8; 2], E> {\n    // DEV-950 AC-1\n}\n"),
    ("src/build/plan.rs", "/* DEV-950 AC-1\n\n   more */\n#[allow(x)]\n#[tokio::test(flavor = \"multi_thread\")]\nasync fn a() {}\n"),
    ("Tests/A.swift", "@Test(arguments: [1].map { $0 })\nfunc a(v: Int) {\n    // DEV-950 AC-1\n}\n"),
    ("Tests/A.swift", "@Test func a() {\n    let r = /[{\"]/\n    // DEV-950 AC-1\n}\n"),
    ("Tests/A.swift", "@Test func `it's {odd`() {\n    // DEV-950 AC-1\n}\n"),
])
def test_ac3_test_code_is_found_in_less_common_forms(path, text):
    # DEV-342 AC-3, DEV-342 AC-4
    assert ("DEV-950", "AC-1") in _proof(path, text)


def test_ac4_swift_xctest_and_test_macro_prove():
    # DEV-342 AC-4
    pairs = _proof("Tests/AdderTests/AdderTests.swift", SWIFT_TEST)
    assert ("DEV-950", "AC-1") in pairs and ("DEV-950", "AC-2") in pairs
    assert pr.read_tests("Tests/AdderTests/AdderTests.swift", SWIFT_TEST).cases == [
        (("AdderTests",), "testAdd"), ((), "addsTwo")]


def test_ac5_citation_outside_test_code_is_not_proof():
    # DEV-342 AC-5
    assert ("DEV-950", "AC-2") not in _proof("src/lib.rs", LIB_RS)
    swift = "// DEV-950 AC-2\nfunc add() -> Int { 2 }\n\nfunc testOne() { }\n"
    assert ("DEV-950", "AC-2") not in _proof("Sources/A.swift", swift)


@pytest.mark.parametrize("path, text", [
    ("Sources/Net.swift", "// DEV-950 AC-1\nclass Net {\n    // DEV-950 AC-1\n    func testConnection() {}\n}\n"),
    ("src/lib.rs", "fn p() {} /* DEV-950 AC-1 */\n#[test]\nfn a() {}\n"),
    ("src/lib.rs", "#[cfg(not(test))]\nmod p {\n    // DEV-950 AC-1\n}\n"),
    ("src/lib.rs", "struct A {\n    #[cfg(test)]\n    x: u8,\n    // DEV-950 AC-1\n    y: u8,\n}\n"),
    ("src/lib.rs", "// DEV-950 AC-1\n\n#[test]\nfn a() {}\n"),
    ("src/lib.rs", "// #[test]\nfn p() {\n    // DEV-950 AC-1\n}\n"),
])
def test_ac5_production_code_that_looks_like_a_test_is_not_proof(path, text):
    # DEV-342 AC-5
    assert _proof(path, text) == {}


@pytest.mark.parametrize("path, piece", [
    ("a.rs", "#[test]\n"), ("a.rs", "/*"), ("a.rs", "#[test] fn a() {"), ("a.rs", "// x\n#[test]\n"), ("a.rs", "r#"),
    ("a.swift", "@Test func a()\n"), ("a.swift", '"\\('), ("a.swift", "#"), ("a.swift", "=/a"), ("a.swift", "@Test("),
])
def test_ac5_scanning_time_grows_with_the_file(path, piece):
    # DEV-342 AC-5: 200 KB takes well under a second; a scanner that rereads the rest of the file needs minutes
    started = time.perf_counter()
    pr.read_tests(path, piece * (200_000 // len(piece)))
    assert time.perf_counter() - started < 10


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
    swift = '''final class X: XCTestCase { func testIt() {
    let a = "}"
    let b = #"} "quoted" }"#
    let c = """
    }
    """
    /* a /* b } */ } */
    let d = "\\(names["}"] ?? "{")"
    // DEV-950 AC-1
}
// DEV-950 AC-2
}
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


def _reported_project(tmp_path) -> Path:
    """The two projects the saved reports were made from: cargo-nextest and Swift 6.0.3 on Linux."""
    return _repo(tmp_path, {
        "calc/Cargo.toml": '[package]\nname = "demo-calc"\nversion = "0.1.0"\n',
        "calc/src/lib.rs": "pub mod shapes;\n\n#[cfg(test)]\nmod tests {\n    // DEV-950 AC-1\n    #[test]\n    fn adds() {}\n}\n",
        "calc/src/shapes/area.rs": "#[cfg(test)]\nmod tests {\n    #[test]\n    fn squares() {}\n}\n",
        "calc/tests/api.rs": "#[test]\nfn adds_from_outside() {}\n\n#[test]\nfn passes() {}\n",
        "Tests/DemoTests/CalcTests.swift": "import XCTest\n\nfinal class CalcTests: XCTestCase {\n    // DEV-950 AC-2\n"
                                           "    func testAdds() {}\n\n    func testPasses() {}\n}\n",
        "Tests/DemoTests/SumTests.swift": "import Testing\n\n@Suite struct SumTests {\n    @Test(\"adds two numbers\") func sums() {}\n\n"
                                          "    @Test(arguments: [1, 2]) func each(value: Int) {}\n}\n\n@Test func freeSum() {}\n",
    })


def test_ac7_junit_from_nextest_and_swift_test_fails_criteria(tmp_path):
    # DEV-342 AC-7
    root = _reported_project(tmp_path)
    texts = drift.native_test_texts(root, citing_only=False)
    expected = {
        "cargo-nextest.xml": {"calc/src/lib.rs", "calc/src/shapes/area.rs", "calc/tests/api.rs"},
        "swift-test.xml": {"Tests/DemoTests/CalcTests.swift"},
        "swift-test-swift-testing.xml": {"Tests/DemoTests/SumTests.swift"},
    }
    for report, files in expected.items():
        unmatched: list = []
        failed = drift.failing_test_files((FIXTURES / report).read_text(encoding="utf-8"), texts, unmatched, root)
        assert failed & set(texts) == files and unmatched == [], report
    for report, criterion in (("cargo-nextest.xml", "AC-1"), ("swift-test.xml", "AC-2")):
        result = drift.run(root, junit_path=str(FIXTURES / report), files=["calc/src/lib.rs", "Tests/DemoTests/CalcTests.swift"])
        assert [f["criterion"] for f in result["failing_proof"]] == [criterion]
        assert result["unmatched_failures"] == []
    (root / "calc" / "src" / "shapes" / "area.rs").unlink()
    result = drift.run(root, junit_path=str(FIXTURES / "cargo-nextest.xml"))
    assert result["unmatched_failures"] == ["demo-calc::shapes::area::tests::squares"]
    assert "- failed test matches no test file: demo-calc::shapes::area::tests::squares" in drift.summary_lines(result)


def _failed(classname: str, name: str) -> str:
    return f'<testsuite><testcase classname="{classname}" name="{name}"><failure/></testcase></testsuite>'


def test_ac7_a_failed_test_is_matched_in_its_own_crate(tmp_path):
    # DEV-342 AC-7: `cargo new --lib` gives every crate a test called it_works
    inline = "#[cfg(test)]\nmod tests {\n    #[test]\n    fn it_works() {} // DEV-950 AC-1\n}\n"
    swift = "import XCTest\nclass %s: XCTestCase {\n    func testIt() {}\n}\n"
    root = _repo(tmp_path, {
        **{f"crates/{x}/Cargo.toml": f'[package]\nname = "{x}"\n' for x in "ab"},
        **{f"crates/{x}/src/lib.rs": inline for x in "ab"},
        "crates/a/src/parse.rs": inline, "crates/a/src/bin/tool.rs": inline, "crates/a/tests/it.rs": "#[test]\nfn it_works() {}\n",
        "Tests/OneTests/A.swift": swift % "A", "Tests/OneTests/B.swift": swift % "B", "Tests/TwoTests/A.swift": swift % "A"})
    texts = drift.native_test_texts(root, citing_only=False)

    def files(classname, name):
        return drift.failing_test_files(_failed(classname, name), texts, [], root) & set(texts)

    assert files("a::it", "it_works") == {"crates/a/tests/it.rs"}
    assert files("a", "parse::tests::it_works") == {"crates/a/src/parse.rs"}
    assert files("b", "tests::it_works") == {"crates/b/src/lib.rs"}
    assert files("OneTests.A", "testIt") == {"Tests/OneTests/A.swift"}
    assert files("OneTests.B", "testIt") == {"Tests/OneTests/B.swift"}


def test_ac7_a_known_test_is_never_called_unmatched(tmp_path):
    # DEV-342 AC-7: the failed test cites nothing, or is a Python test outside tests/
    root = _repo(tmp_path, {"src/lib.rs": "#[test]\nfn plain() {}\n", "pkg/test_x.py": "def test_a(): pass\n"})
    texts = drift.native_test_texts(root, citing_only=False)
    unmatched: list = []
    drift.failing_test_files(_failed("app", "plain"), texts, unmatched, root)
    drift.failing_test_files(_failed("pkg.test_x", "test_a"), texts, unmatched, root)
    assert unmatched == []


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
