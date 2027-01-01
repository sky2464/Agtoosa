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
