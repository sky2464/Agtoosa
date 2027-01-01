import subprocess
import pytest
from agtoosa.workflow import case_repair


def test_case_collision(tmp_path):  # DEV-394 AC-1
    (tmp_path / "Docs/Context").mkdir(parents=True)
    (tmp_path / "Docs/Context/start.md").write_text("content")
    readme = tmp_path / "README.md"
    readme.write_text("[file](Docs/Context/start.md#a) [url](https://example.org/Docs/)")
    for args in (["init", "-q"], ["add", "."]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    pairs, links = case_repair.plan(tmp_path)
    assert len(pairs) == 2
    assert links[readme] == "[file](docs/context/start.md#a) [url](https://example.org/Docs/)"
    (tmp_path / "docs-rename").mkdir()
    with pytest.raises(ValueError):
        case_repair.plan(tmp_path)


def test_lines_that_still_name_the_old_folder(tmp_path):  # DEV-398 AC-3
    files = {
        "Docs/Context/start.md": "see `Docs/Context/start.md`, [me](../Context/start.md)\n",
        "app/repos.yml": "one: 1\nplan: Docs/Master-Plan.md\n",
        "app/run.py": "P = 'Docs/Master-Plan.md'  # and ./Docs/a.md\nQ = 'docs/fine.md'\nR = 'other/Docs/x.md'\nS = f'${ROOT}/Docs/z.md'\n",
        "Docs/tools/old.sh": "cat Docs/a.md\n",
        "app/x.json": '{"u": "https://github.com/o/r/blob/main/Docs/a.md", "v": "https://example.org/Docs/a.md"}\n',
        "Docs/Master-Plan.md": "plan\n",
        "legacy/a.yml": "p: Docs/a.md\n", "archive/a.yml": "p: Docs/a.md\n", "tests/fixtures/a.yml": "p: Docs/a.md\n",
        "bin.dat": "\0 Docs/a.md\n", "big.txt": "Docs/a.md\n" * 120_000,
    }
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    for args in (["init", "-q"], ["add", "-f", "."]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    (tmp_path / "untracked.yml").write_text("p: Docs/a.md")
    pairs, links = case_repair.plan(tmp_path)
    found, skipped = case_repair.references(tmp_path, pairs, links)
    assert [(r["path"], r["line"], r["old"]) for r in found] == [
        ("app/repos.yml", 2, "Docs/Master-Plan.md"), ("app/run.py", 1, "Docs/Master-Plan.md"), ("app/run.py", 1, "Docs/a.md"),
        ("app/run.py", 4, "Docs/z.md"), ("app/x.json", 1, "Docs/a.md"),
        ("Docs/tools/old.sh", 1, "Docs/a.md"), ("Docs/Context/start.md", 1, "Docs/Context/start.md")]
    assert skipped == 2 and case_repair.references(tmp_path, []) == ([], 0)
    assert all((tmp_path / name).read_bytes() == text.encode("utf-8") for name, text in files.items())
    from agtoosa.workflow import doctor
    assert "7 line(s) name the old folder" in doctor.check_docs_case(tmp_path)["message"]


def _repo(tmp_path, files):
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    for args in (["init", "-q"], ["add", "-f", "."]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    pairs, links = case_repair.plan(tmp_path)
    return pairs, links


DREAM = {
    "Docs/Master-Plan.md": "plan\n",
    "Docs/Context/tech-stack.md": "stack\n",
    "Docs/tools/agtoosa-verify.sh": "# usage: Docs/agtoosa-verify.sh\ncat Docs/Context/tech-stack.md\n"
                                    "f=docs/Context/tech-stack.md; [ -f $f ] || f=Docs/Context/tech-stack.md\n"
                                    "ls Docs/AgToosa_TestPlan-\ncat Docs/nowhere/ghost.md\n",
    "Docs/other/agtoosa-dup.sh": "x\n", "Docs/more/agtoosa-dup.sh": "y\n",
    "app/run.py": "A = 'Docs/agtoosa-dup.sh'\n",
    "reports/dream-report.md": "see Docs/Master-Plan.md\n",
    "CHANGELOG.md": "# Changelog\n\n## [0.2.0]\n- now Docs/Master-Plan.md\n\n## [0.1.0]\n- then Docs/Master-Plan.md\n",
    "README.md": "read Docs/Master-Plan.md\n",
}


def _kinds(found):
    return {(r["path"], r["line"], r["old"]): (r["kind"], r["new"]) for r in found}


def test_every_earlier_spelling_reaches_its_final_path(tmp_path):  # DEV-408 AC-3
    pairs, links = _repo(tmp_path, DREAM)
    assert ("Docs/Context", "docs/Context") not in pairs and any(new == "docs/context" for _, new in pairs)
    assert "Docs/Context" in case_repair.spellings(pairs) or "Docs" in case_repair.spellings(pairs)
    kinds = _kinds(case_repair.references(tmp_path, pairs, links)[0])
    assert kinds[("Docs/tools/agtoosa-verify.sh", 2, "Docs/Context/tech-stack.md")] == ("code", "docs/context/tech-stack.md")


def test_a_fallback_line_is_listed_once_and_never_rewritten(tmp_path):  # DEV-408 AC-4
    pairs, links = _repo(tmp_path, DREAM)
    found = case_repair.references(tmp_path, pairs, links)[0]
    line3 = [r for r in found if r["path"] == "Docs/tools/agtoosa-verify.sh" and r["line"] == 3]
    assert [r["kind"] for r in line3] == ["fallback"]
    assert tmp_path / "Docs/tools/agtoosa-verify.sh" in case_repair.rewrite(tmp_path, found, links)
    new = case_repair.rewrite(tmp_path, found, links)[tmp_path / "Docs/tools/agtoosa-verify.sh"].splitlines()
    assert new[2] == DREAM["Docs/tools/agtoosa-verify.sh"].splitlines()[2]


def test_a_missing_target_is_fixed_only_when_one_file_has_its_name(tmp_path):  # DEV-408 AC-6
    pairs, links = _repo(tmp_path, DREAM)
    found = case_repair.references(tmp_path, pairs, links)[0]
    kinds = _kinds(found)
    assert kinds[("Docs/tools/agtoosa-verify.sh", 1, "Docs/agtoosa-verify.sh")] == ("code", "docs/tools/agtoosa-verify.sh")
    assert kinds[("app/run.py", 1, "Docs/agtoosa-dup.sh")][0] == "broken"  # two files with that name
    assert kinds[("Docs/tools/agtoosa-verify.sh", 5, "Docs/nowhere/ghost.md")][0] == "broken"  # none
    assert kinds[("Docs/tools/agtoosa-verify.sh", 4, "Docs/AgToosa_TestPlan-")] == ("code", "docs/AgToosa_TestPlan-")
    texts = case_repair.rewrite(tmp_path, found, links)
    assert tmp_path / "app/run.py" not in texts
    lines = texts[tmp_path / "Docs/tools/agtoosa-verify.sh"].splitlines()
    assert lines[0] == "# usage: docs/tools/agtoosa-verify.sh" and lines[4] == "cat Docs/nowhere/ghost.md"
    assert lines[1] == "cat docs/context/tech-stack.md"


def test_history_is_classified_and_never_rewritten(tmp_path):  # DEV-408 AC-7
    pairs, links = _repo(tmp_path, DREAM)
    found = case_repair.references(tmp_path, pairs, links)[0]
    kinds = _kinds(found)
    assert kinds[("reports/dream-report.md", 1, "Docs/Master-Plan.md")][0] == "history"
    assert kinds[("CHANGELOG.md", 7, "Docs/Master-Plan.md")][0] == "history"
    assert kinds[("CHANGELOG.md", 4, "Docs/Master-Plan.md")][0] == "document"
    assert kinds[("README.md", 1, "Docs/Master-Plan.md")][0] == "document"
    assert all(path.suffix != ".md" for path in case_repair.rewrite(tmp_path, found, links))
