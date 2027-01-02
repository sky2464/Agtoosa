"""Spec-to-code drift gate (DEV-279): unowned code, lost proof, allowlist, override, malformed spec.

Proof map (one line cites the story and the criterion, which is what the gate reads):
- DEV-279 AC-1: test_ac1_unowned_code_is_reported_as_unspecified, test_ac1_allowlist_skips_generated_and_vendor_paths
- DEV-279 AC-2: test_ac2_lost_proof_blocks_and_names_the_criterion, test_ac2_failing_proof_from_junit_blocks
- DEV-279 AC-3: test_ac3_spec_drift_proposes_amendment_and_never_edits_a_spec
- DEV-279 AC-4: test_ac4_override_needs_a_recorded_decision_and_expires, test_pr_comment_carries_the_drift_summary
- DEV-308 AC-1: test_spec_moved_to_the_archive_with_its_code_passes, test_spec_written_and_archived_in_one_branch_passes
- DEV-308 AC-2: test_older_archived_spec_never_owns_a_change, test_editing_or_renaming_an_older_archived_spec_does_not_revive_it
- DEV-308 AC-3: test_archived_specs_do_not_count_without_a_readable_base
- DEV-308 AC-4: test_archived_spec_keeps_the_other_checks, test_archiving_the_last_spec_keeps_the_gate_on
- DEV-308 AC-5: test_drift_never_proposes_amending_an_archived_spec
- DEV-399 AC-4: test_a_fix_after_the_archive_commit_still_has_its_owner, test_only_this_branch_s_archive_counts_for_a_late_fix
- DEV-308 AC-6: test_local_review_notes_committed_files_it_did_not_check
"""

import datetime
import json
import subprocess
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import spec_drift as drift

from test_change_base import branched, commit, latest_commit_only, write

SPEC = """# DEV-901: Demo feature

> **Status:** {status}

## 2. Acceptance Criteria

- **AC-1**: it adds
- **AC-2**: it subtracts

## 3. Tasks

- [ ] **Task 1.1**: Build `pkg/calc.py` and the `pkg/ops/` package.
"""
TEST = '"""Proves DEV-901 AC-1 and AC-2."""\n\n\ndef test_it():\n    assert True\n'


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *argv], check=True,
                   capture_output=True)


def _workspace(tmp_path: Path, status: str = "Build-ready", tests: bool = True) -> Path:
    (tmp_path / "docs" / "specs").mkdir(parents=True)
    (tmp_path / "docs" / "specs" / "spec-DEV-901-demo.md").write_text(SPEC.format(status=status), encoding="utf-8")
    (tmp_path / "pkg" / "ops").mkdir(parents=True)
    (tmp_path / "pkg" / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    if tests:
        (tmp_path / "tests" / "test_calc.py").write_text(TEST, encoding="utf-8")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def _blocked(root: Path, base: str = "HEAD") -> dict:
    return drift.run(root, base_ref=base)


def test_owned_change_with_proof_passes(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "calc.py").write_text("def add(a, b):\n    return b + a\n", encoding="utf-8")
    result = _blocked(root)
    assert not result["blocked"], drift.summary_lines(result)
    assert result["affected"][0]["story"] == "DEV-901"
    assert {c["state"] for c in result["affected"][0]["criteria"]} == {"proven"}


def test_ac1_unowned_code_is_reported_as_unspecified(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    (root / "pkg" / "ops" / "mul.py").write_text("y = 2\n", encoding="utf-8")  # inside an owned directory
    result = _blocked(root)
    assert result["blocked"]
    assert result["unspecified"] == ["pkg/rogue.py"]
    assert "no owning spec" in result["findings"][0].message


def test_ac1_allowlist_skips_generated_and_vendor_paths(tmp_path):
    root = _workspace(tmp_path)
    for rel in ("build/lib/gen.py", "vendor/lib.py", "pkg/api_pb2.py", "docs/tool.py"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("z = 1\n", encoding="utf-8")
    assert not _blocked(root)["blocked"]
    (root / "gen").mkdir()
    (root / "gen" / "out.py").write_text("q = 1\n", encoding="utf-8")
    assert _blocked(root)["unspecified"] == ["gen/out.py"]
    (root / "docs" / "spec-drift.json").write_text(json.dumps({"allowlist": ["gen/*"]}), encoding="utf-8")
    assert not _blocked(root)["blocked"]


def test_unapproved_owner_does_not_count(tmp_path):
    root = _workspace(tmp_path, status="Planned")
    (root / "pkg" / "calc.py").write_text("def add(a, b):\n    return 0\n", encoding="utf-8")
    result = _blocked(root)
    assert result["blocked"] and result["unapproved_owner"][0]["specs"] == ["DEV-901"]


def test_ac2_lost_proof_blocks_and_names_the_criterion(tmp_path):
    root = _workspace(tmp_path)
    (root / "tests" / "test_calc.py").write_text('"""Proves DEV-901 AC-1."""\n\n\ndef test_it():\n    assert True\n',
                                                 encoding="utf-8")
    result = _blocked(root)
    assert result["blocked"]
    assert [(i["story"], i["criterion"]) for i in result["lost_proof"]] == [("DEV-901", "AC-2")]
    states = {c["id"]: c["state"] for c in result["affected"][0]["criteria"]}
    assert states == {"AC-1": "proven", "AC-2": "lost"}


def test_ac2_failing_proof_from_junit_blocks(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "calc.py").write_text("def add(a, b):\n    return 1\n", encoding="utf-8")
    junit = tmp_path.parent / f"{tmp_path.name}-junit.xml"
    junit.write_text('<testsuite><testcase classname="tests.test_calc" name="test_it"><failure message="x"/></testcase>'
                     "</testsuite>", encoding="utf-8")
    result = drift.run(root, base_ref="HEAD", junit_path=str(junit))
    assert result["blocked"] and {i["criterion"] for i in result["failing_proof"]} == {"AC-1", "AC-2"}
    junit.write_text("<not xml", encoding="utf-8")
    with pytest.raises(drift.DriftConfigError):
        drift.run(root, base_ref="HEAD", junit_path=str(junit))


def test_edited_spec_with_unproven_criterion_blocks(tmp_path):
    root = _workspace(tmp_path, tests=False)
    spec = root / "docs" / "specs" / "spec-DEV-901-demo.md"
    spec.write_text(spec.read_text(encoding="utf-8") + "\nNote.\n", encoding="utf-8")
    result = _blocked(root)
    assert {i["criterion"] for i in result["unproven"]} == {"AC-1", "AC-2"} and result["blocked"]


def test_proof_pairing_rules():
    one = drift.proof_pairs({"tests/a.py": "# DEV-1\n# AC-1 AC-2"})
    assert ("DEV-1", "AC-2") in one
    many = drift.proof_pairs({"tests/a.py": "DEV-1 AC-1\nDEV-2\nAC-2"})
    assert ("DEV-1", "AC-1") in many and ("DEV-2", "AC-2") not in many and ("DEV-1", "AC-2") not in many


def test_ac4_override_needs_a_recorded_decision_and_expires(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    assert _blocked(root)["blocked"]
    approved = root / ".agtoosa" / "overrides" / "approved.json"
    approved.parent.mkdir(parents=True)
    record = {"id": "abc123", "rule": drift.RULE_ID, "scope": "pkg/rogue.py", "reason": "prototype for the demo",
              "approved_by": "navid", "approved_on": "2026-12-01",
              "expires": (datetime.date.today() + datetime.timedelta(days=5)).isoformat()}
    approved.write_text(json.dumps([record]), encoding="utf-8")
    result = _blocked(root)
    assert not result["blocked"] and result["overridden"][0]["approved_by"] == "navid"
    assert any("overridden by navid" in line for line in drift.summary_lines(result))
    record["expires"] = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    approved.write_text(json.dumps([record]), encoding="utf-8")
    assert _blocked(root)["blocked"]
    record.update(expires=(datetime.date.today() + datetime.timedelta(days=5)).isoformat(), scope="other/*")
    approved.write_text(json.dumps([record]), encoding="utf-8")
    assert _blocked(root)["blocked"]


def test_malformed_spec_blocks_only_when_changed(tmp_path):
    root = _workspace(tmp_path)
    bad = root / "docs" / "specs" / "spec-DEV-902-bad.md"
    bad.write_text("no heading here\n- `pkg/x.py`\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "bad spec")
    clean = _blocked(root)
    assert not clean["blocked"] and clean["skipped_malformed"][0]["path"].endswith("spec-DEV-902-bad.md")
    bad.write_text("# DEV-902: Bad\n\n> **Status:** Done\n\nno criteria\n", encoding="utf-8")
    result = _blocked(root)
    assert result["blocked"] and "no acceptance criteria" in result["malformed"][0]["problem"]


def test_unreadable_allowlist_is_a_config_error(tmp_path):
    root = _workspace(tmp_path)
    (root / "docs" / "spec-drift.json").write_text("{nope", encoding="utf-8")
    with pytest.raises(drift.DriftConfigError):
        drift.run(root, base_ref="HEAD")


def test_diff_base_finds_committed_changes(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "rogue")
    assert not _blocked(root)["blocked"]  # nothing differs from HEAD
    assert _blocked(root, base="HEAD~1")["unspecified"] == ["pkg/rogue.py"]


def test_review_strict_fails_then_passes_when_specs_are_in_sync(tmp_path, capsys):
    root = _workspace(tmp_path)
    assert main(["-C", str(root), "graph", "build"]) == 0
    capsys.readouterr()
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    assert main(["-C", str(root), "review", "--strict"]) == 1
    out = capsys.readouterr().out
    assert "SPEC_DRIFT" in out and "no owning spec" in out
    spec = root / "docs" / "specs" / "spec-DEV-901-demo.md"
    spec.write_text(spec.read_text(encoding="utf-8").replace("Build `pkg/calc.py`", "Build `pkg/calc.py`, `pkg/rogue.py`"),
                    encoding="utf-8")
    assert main(["-C", str(root), "graph", "build"]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "review", "--strict", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["spec_drift"]["blocked"] is False


def test_review_skips_the_gate_when_a_project_has_no_specs(tmp_path, capsys):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(tmp_path, "init", "-q")
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    capsys.readouterr()
    assert main(["-C", str(tmp_path), "review", "--strict", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["spec_drift"] is None


def test_ac3_spec_drift_proposes_amendment_and_never_edits_a_spec(tmp_path, capsys):
    root = _workspace(tmp_path)
    spec = root / "docs" / "specs" / "spec-DEV-901-demo.md"
    before = spec.read_text(encoding="utf-8")
    (root / "pkg" / "extra.py").write_text("x = 1\n", encoding="utf-8")
    (root / "other").mkdir()
    (root / "other" / "tool.py").write_text("y = 1\n", encoding="utf-8")
    assert main(["-C", str(root), "spec", "drift", "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    by_story = {p["story"]: p for p in data["proposals"]}
    assert by_story["DEV-901"]["paths"] == ["pkg/extra.py"]
    assert by_story["DEV-901"]["command"].startswith("agtoosa spec amend DEV-901")
    assert by_story[""]["action"] == "new" and by_story[""]["paths"] == ["other/tool.py"]
    assert spec.read_text(encoding="utf-8") == before
    assert main(["-C", str(root), "spec", "drift"]) == 1
    assert "Proposal (amend DEV-901)" in capsys.readouterr().out


def test_pr_comment_carries_the_drift_summary(tmp_path):
    from agtoosa.review.ci import spec_drift_markdown

    root = _workspace(tmp_path)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    text = "\n".join(spec_drift_markdown(drift.public_view(_blocked(root))))
    assert "Spec Drift (🚫 blocked)" in text and "pkg/rogue.py" in text and "override propose AGT-SPEC_DRIFT" in text


# --- specs archived in the same change (DEV-308) ---------------------------------------------------

ACTIVE_SPEC = Path("docs") / "specs" / "spec-DEV-901-demo.md"
ARCHIVE = Path("docs") / "archive" / "specs"


def _archive_workspace(tmp_path: Path) -> Path:
    """A base commit with an active DEV-901 and an archived DEV-800 that owns ``pkg/old.py``."""
    root = _workspace(tmp_path)
    (root / ".gitignore").write_text(".agtoosa/\n", encoding="utf-8")
    (root / ARCHIVE).mkdir(parents=True)
    old = SPEC.format(status="✅ Shipped").replace("DEV-901", "DEV-800").replace("pkg/calc.py", "pkg/old.py")
    (root / ARCHIVE / "spec-DEV-800-old.md").write_text(old.replace(" and the `pkg/ops/` package", ""), encoding="utf-8")
    (root / "pkg" / "old.py").write_text("x = 1\n", encoding="utf-8")
    (root / "tests" / "test_old.py").write_text(TEST.replace("DEV-901", "DEV-800"), encoding="utf-8")
    _commit(root, "archive base")
    _git(root, "branch", "trunk")
    return root


def _commit(root: Path, message: str) -> None:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)


def _ship_demo(root: Path) -> None:
    """What ``agtoosa ship --release`` does to the spec file, next to a code change it owns."""
    (root / "pkg" / "calc.py").write_text("def add(a, b):\n    return b + a\n", encoding="utf-8")
    text = (root / ACTIVE_SPEC).read_text(encoding="utf-8").replace("Build-ready", "✅ Shipped")
    (root / ACTIVE_SPEC).unlink()
    (root / ARCHIVE / ACTIVE_SPEC.name).write_text(text, encoding="utf-8")


def _ci(root: Path, capsys) -> int:
    assert main(["-C", str(root), "graph", "build"]) == 0
    code = main(["-C", str(root), "ci", "review", "--base-ref", "trunk"])
    capsys.readouterr()
    return code


def test_spec_moved_to_the_archive_with_its_code_passes(tmp_path, capsys):
    root = _archive_workspace(tmp_path)
    _ship_demo(root)
    assert not _blocked(root)["blocked"]  # not committed yet
    _commit(root, "ship")
    result = _blocked(root, base="trunk")
    assert not result["blocked"], drift.summary_lines(result)
    assert [s["story"] for s in result["affected"]] == ["DEV-901"]
    assert _ci(root, capsys) == 0


def test_spec_written_and_archived_in_one_branch_passes(tmp_path, capsys):
    root = _archive_workspace(tmp_path)
    text = SPEC.format(status="✅ Shipped").replace("DEV-901", "DEV-902").replace("pkg/calc.py", "pkg/new.py")
    (root / ARCHIVE / "spec-DEV-902-new.md").write_text(text, encoding="utf-8")
    (root / "pkg" / "new.py").write_text("x = 1\n", encoding="utf-8")
    (root / "tests" / "test_new.py").write_text(TEST.replace("DEV-901", "DEV-902"), encoding="utf-8")
    _commit(root, "ship")
    assert _ci(root, capsys) == 0


def test_older_archived_spec_never_owns_a_change(tmp_path, capsys):
    root = _archive_workspace(tmp_path)
    (root / "pkg" / "old.py").write_text("x = 2\n", encoding="utf-8")
    _ship_demo(root)  # another spec archived in the same change must not help
    _commit(root, "change old code")
    result = _blocked(root, base="trunk")
    assert result["unspecified"] == ["pkg/old.py"]
    assert "no owning spec" in result["findings"][0].message
    assert _ci(root, capsys) == 1


@pytest.mark.parametrize("new_name", ["spec-DEV-800-old.md", "spec-DEV-800-renamed.md", "spec-DEV-999-other-id.md"])
def test_editing_or_renaming_an_older_archived_spec_does_not_revive_it(tmp_path, new_name):
    root = _archive_workspace(tmp_path)
    (root / "pkg" / "old.py").write_text("x = 2\n", encoding="utf-8")
    old = root / ARCHIVE / "spec-DEV-800-old.md"
    text = old.read_text(encoding="utf-8") + "\nA later note.\n"
    old.unlink()
    (root / ARCHIVE / new_name).write_text(text, encoding="utf-8")
    assert _blocked(root)["unspecified"] == ["pkg/old.py"]
    _commit(root, "touch the archive")
    assert _blocked(root, base="trunk")["unspecified"] == ["pkg/old.py"]


def test_a_fix_after_the_archive_commit_still_has_its_owner(tmp_path, capsys):
    root = _archive_workspace(tmp_path)
    _git(root, "branch", "-M", "main")
    _git(root, "switch", "-q", "-c", "feat")
    _ship_demo(root)
    _commit(root, "ship, then CI fails")
    (root / "pkg" / "calc.py").write_text("def add(a, b):\n    return a + b + 0\n", encoding="utf-8")
    result = _blocked(root)
    assert not result["blocked"], drift.summary_lines(result)
    assert [s["story"] for s in result["affected"]] == ["DEV-901"]
    assert main(["-C", str(root), "graph", "build"]) == 0
    assert main(["-C", str(root), "review", "--strict"]) == 0
    capsys.readouterr()


def test_only_this_branch_s_archive_counts_for_a_late_fix(tmp_path, monkeypatch):
    root = _archive_workspace(tmp_path)
    _git(root, "branch", "-M", "main")
    _ship_demo(root)
    _commit(root, "shipped on main")
    _git(root, "switch", "-q", "-c", "next")
    (root / "pkg" / "calc.py").write_text("x = 3\n", encoding="utf-8")
    (root / "pkg" / "old.py").write_text("x = 3\n", encoding="utf-8")
    from agtoosa.workflow import change_base
    monkeypatch.setattr(change_base, "_fetch", lambda *_a: pytest.fail("a local review downloads nothing"))
    assert _blocked(root)["unspecified"] == ["pkg/calc.py", "pkg/old.py"]
    _git(root, "branch", "-M", "main", "other")  # no known default branch: the old rule applies
    assert _blocked(root)["unspecified"] == ["pkg/calc.py", "pkg/old.py"]


def test_archived_specs_do_not_count_without_a_readable_base(tmp_path):
    root = _archive_workspace(tmp_path)
    _ship_demo(root)
    for base in (None, "no-such-ref"):
        result = drift.run(root, base_ref=base)
        assert result["unspecified"] == ["pkg/calc.py"], base
        assert not [s for s in result["specs"] if s["path"].startswith("docs/archive/")]


def test_archived_spec_keeps_the_other_checks(tmp_path):
    root = _archive_workspace(tmp_path)
    _ship_demo(root)
    archived = root / ARCHIVE / ACTIVE_SPEC.name
    shipped = archived.read_text(encoding="utf-8")
    archived.write_text(shipped.replace("✅ Shipped", "Planned"), encoding="utf-8")
    assert _blocked(root)["unapproved_owner"] == [{"path": "pkg/calc.py", "specs": ["DEV-901"]}]
    archived.write_text(shipped.replace("**AC-", "**XX-"), encoding="utf-8")
    assert _blocked(root)["malformed"]
    archived.write_text(shipped.replace("- **AC-2**", "- **AC-3**: untested\n- **AC-2**"), encoding="utf-8")
    assert [i["criterion"] for i in _blocked(root)["unproven"]] == ["AC-3"]


def test_archiving_the_last_spec_keeps_the_gate_on(tmp_path, capsys):
    root = _archive_workspace(tmp_path)
    _ship_demo(root)
    assert not list((root / "docs" / "specs").glob("spec-DEV-*.md"))
    _commit(root, "ship the last spec")
    assert _ci(root, capsys) == 0
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    _commit(root, "rogue")
    assert _ci(root, capsys) == 1


def test_drift_never_proposes_amending_an_archived_spec(tmp_path):
    root = _archive_workspace(tmp_path)
    _ship_demo(root)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    result = _blocked(root)
    assert result["unspecified"] == ["pkg/rogue.py"]
    assert [(p["action"], p["story"]) for p in drift.propose_amendments(result, result["specs"])] == [("new", "")]


def test_local_review_notes_committed_files_it_did_not_check(tmp_path, capsys):
    root = _archive_workspace(tmp_path)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    _commit(root, "rogue")
    assert main(["-C", str(root), "graph", "build"]) == 0

    def review(*extra: str):
        capsys.readouterr()
        code = main(["-C", str(root), "review", "--strict", *extra])
        return code, capsys.readouterr()

    code, seen = review()
    assert code == 0 and "not checked" not in seen.err  # no remote branch to compare with
    _git(root, "update-ref", "refs/remotes/origin/main", "trunk")
    code, noted = review()
    assert code == 0 and noted.out == seen.out
    assert "1 committed file(s)" in noted.err and "agtoosa ci review --base-ref origin/main" in noted.err
    code, as_json = review("--json")
    assert code == 0 and json.loads(as_json.out)["verdict"] == "APPROVED" and "not checked" in as_json.err
    code, as_sarif = review("--format", "sarif")
    assert json.loads(as_sarif.out)["version"] == "2.1.0" and "not checked" in as_sarif.err
    assert "not checked" not in review("--diff", "origin/main")[1].err
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    assert "not checked" not in review()[1].err  # nothing left unchecked


def test_changed_files_are_the_branchs_own_and_whole(tmp_path):
    # DEV-317 AC-2 AC-3
    repo = tmp_path / "up"
    branched(repo)
    for name in ("mine 2.py", "café.py", "gone.py", ".agtoosa/state.json"):
        write(repo, name)
    write(repo, "old name.py", "a long enough file to be seen as renamed\n" * 5)
    write(repo, "staged old.py", "another file that is long enough to rename\n" * 5)
    commit(repo, "more")
    _git(repo, "mv", "old name.py", "new name.py")
    _git(repo, "rm", "-q", "gone.py")
    commit(repo, "rename")
    _git(repo, "mv", "staged old.py", "staged new.py")
    write(repo, "mine.py", "edited\n")
    write(repo, "draft é.py")
    (repo / "two.py").unlink()
    assert drift.changed_files(repo, "main") == sorted(
        ["mine.py", "mine 2.py", "café.py", "new name.py", "staged new.py", "draft é.py"])
    assert drift.changed_files(repo, None) == sorted(["mine.py", "staged new.py", "draft é.py"])


def test_lost_proof_is_seen_when_the_base_had_to_be_downloaded(tmp_path):
    # DEV-317 AC-4
    (tmp_path / "up").mkdir()
    up = _workspace(tmp_path / "up")
    _git(up, "branch", "-M", "main")
    _git(up, "switch", "-qc", "feat")
    (up / "pkg" / "calc.py").write_text("def add(a, b):\n    return b + a\n", encoding="utf-8")
    (up / "tests" / "test_calc.py").write_text("def test_add():\n    pass\n", encoding="utf-8")
    commit(up, "drop the proof")
    clone = latest_commit_only(tmp_path)
    seen = [_blocked(clone, "origin/main")["findings"], _blocked(up, "main")["findings"]]
    assert [f.message for f in seen[0]] == [f.message for f in seen[1]] and seen[0]


def test_moving_an_unbuilt_story_to_another_release_is_not_drift(tmp_path):
    # DEV-423 AC-1
    import subprocess

    from agtoosa.workflow import spec_drift

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=tmp_path, check=True, capture_output=True)

    spec = tmp_path / "docs" / "specs" / "spec-DEV-001-x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# DEV-001: X\n\n> **Target version:** 0.1.8  \n\nbody\n", encoding="utf-8")
    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "spec")
    spec.write_text("# DEV-001: X\n\n> **Target version:** 0.1.9  \n\nbody\n", encoding="utf-8")
    assert spec_drift.retargeted_specs(tmp_path, "HEAD") == {"docs/specs/spec-DEV-001-x.md"}
    spec.write_text("# DEV-001: X\n\n> **Target version:** 0.1.9  \n\nother body\n", encoding="utf-8")
    assert spec_drift.retargeted_specs(tmp_path, "HEAD") == set()
