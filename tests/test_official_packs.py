"""DEV-333: the official packs are complete, install in full and ship inside the wheel."""

import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import official_packs as op
from agtoosa.workflow import registry as rg

REPO = Path(__file__).resolve().parents[1]
DOCS = {"manifest.json", "SKILL.md", "EXAMPLES.md", "COMPATIBILITY.md", "MAINTENANCE.md"}


def written(root, name):
    base = root / ".agtoosa/packs" / name / name
    return {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}


@pytest.fixture
def ws(tmp_path, monkeypatch):
    (tmp_path / ".agtoosa").mkdir()
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.mark.parametrize("name", ["api", "infra", "react", "security", "web"])
def test_each_pack_installs_its_five_files(ws, capsys, name):
    # DEV-333 AC-1
    assert main(["registry", "install", name, "--yes"]) == 0
    assert written(ws, name) == DOCS
    for rel in DOCS:
        assert (ws / ".agtoosa/packs" / name / name / rel).read_text(encoding="utf-8") == (op.PACKS_DIR / name / rel).read_text(encoding="utf-8")
    assert "SKILL.md" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["ext-ml-pipeline", "ext-react-native", "preset-fullstack-ml"])
def test_ported_packs_write_every_listed_file(ws, name):
    # DEV-333 AC-2
    assert main(["registry", "install", name, "--yes"]) == 0
    assert written(ws, name) == set(op.read_manifest(op.PACKS_DIR / name)["files"])


def test_preset_installs_the_packs_it_includes(ws):
    # DEV-333 AC-2
    assert main(["registry", "install", "preset-fullstack-ml", "--yes"]) == 0
    assert set(rg.installed(ws)) == {"preset-fullstack-ml", "ext-ml-pipeline", "ext-react-native"}
    assert written(ws, "ext-ml-pipeline") == written(ws, "ext-react-native") == DOCS


def test_web_stack_is_unchanged_by_the_move_to_data_files():
    assert rg.official_index()["packs"]["web-stack"] == {
        "version": "1.0.0", "kind": "preset", "summary": "Preset: web, api and security together",
        "sha256": "a0f7ce09cfe676d13c183dbdec30389c6ca6c388d50f9e30577775f644536b39"}


def test_every_pack_in_the_migration_table_is_in_the_registry(ws, capsys):
    # DEV-333 AC-2
    section = (REPO / "docs/legacy-migration.md").read_text(encoding="utf-8").split("## Packs")[1].split("\n## ")[0]
    names = re.findall(r"^\| `[\w-]+` \| `([\w-]+)` \|$", section, re.M)
    assert len(names) == 8
    assert main(["registry", "list"]) == 0
    shown = {line.split()[1] for line in capsys.readouterr().out.splitlines()}
    assert set(names) <= shown


def test_commands_named_in_the_packs_exist(ws, capsys):
    for name, pack in op.PACKS.items():
        for text in pack["files"].values():
            for action in re.findall(r"agtoosa registry (\w+)", text):
                assert main(["registry", action, name, "--yes"]) == 0
    capsys.readouterr()


def test_unknown_attribute_is_still_an_attribute_error():
    with pytest.raises(AttributeError):
        op.NOPE


def test_wheel_contains_the_packs_and_loads_them(tmp_path):
    # DEV-333 AC-5
    src = tmp_path / "src"
    src.mkdir()
    shutil.copytree(REPO / "agtoosa", src / "agtoosa", ignore=shutil.ignore_patterns("__pycache__"))
    for rel in ("pyproject.toml", "README.md", "MANIFEST.in"):
        shutil.copy(REPO / rel, src / rel)
    code = "import sys; from setuptools import build_meta; print(build_meta.build_wheel(sys.argv[1]))"
    res = subprocess.run([sys.executable, "-c", code, str(tmp_path)], cwd=src, capture_output=True, text=True, timeout=300)
    assert res.returncode == 0, res.stderr[-2000:]
    site = tmp_path / "site"
    with zipfile.ZipFile(next(tmp_path.glob("*.whl"))) as wheel:
        wheel.extractall(site)
    probe = "import sys; sys.path.insert(0, sys.argv[1]); from agtoosa.cli.main import main; sys.exit(main(['registry', 'validate']))"
    out = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", probe, str(site)], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert out.returncode == 0, out.stdout + out.stderr
    assert f"{len(op.PACKS)} of {len(op.PACKS)} packs are valid" in out.stdout


def test_standalone_binary_bundles_the_packs():
    # DEV-333 AC-5
    assert "'agtoosa/workflow/packs'" in (REPO / "scripts/agtoosa.spec").read_text(encoding="utf-8")
