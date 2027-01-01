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
