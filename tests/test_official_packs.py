"""DEV-333: the official packs ship as data files and carry the full set of pack documents."""

import json
import os
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

from agtoosa.workflow import official_packs as op
from agtoosa.workflow import registry as rg

REPO = Path(__file__).resolve().parent.parent
NAMES = ("api", "infra", "react", "security", "web")
FILES = {"manifest.json", "SKILL.md", "EXAMPLES.md", "COMPATIBILITY.md", "MAINTENANCE.md"}


def _install(cwd: Path, name: str, pythonpath: Path) -> None:
    env = dict(os.environ, PYTHONPATH=str(pythonpath), PYTHONIOENCODING="utf-8")
    res = subprocess.run([sys.executable, "-m", "agtoosa", "registry", "install", name, "--yes"], cwd=cwd, env=env,
                         capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert res.returncode == 0, res.stdout + res.stderr


@pytest.mark.parametrize("name", NAMES)
def test_install_writes_all_five_files(tmp_path, name):
    # DEV-333 AC-1
    _install(tmp_path, name, REPO)
    out = tmp_path / ".agtoosa" / "packs" / name / name
    assert {p.name for p in out.iterdir()} == FILES
    for f in FILES:
        assert (out / f).read_text(encoding="utf-8") == (op.PACK_DIR / name / f).read_text(encoding="utf-8")
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["name"] == name and set(manifest["files"]) == FILES


def test_an_unreadable_pack_is_left_out_and_the_rest_still_load(tmp_path):
    # DEV-333 AC-1
    shutil.copytree(op.PACK_DIR / "api", tmp_path / "api")
    shutil.copytree(op.PACK_DIR / "web", tmp_path / "web")
    (tmp_path / "web" / "EXAMPLES.md").unlink()
    (tmp_path / "bad").mkdir()
    (tmp_path / "bad" / "manifest.json").write_text("{not json", encoding="utf-8")
    assert set(op.load_packs(tmp_path)) == {"api"}
    assert op.load_packs(tmp_path / "missing") == {}


def test_every_pack_file_is_declared_for_packaging():
    # DEV-333 AC-5
    patterns = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]["package-data"]["agtoosa"]
    package = REPO / "agtoosa"
    declared = {p for pattern in patterns for p in package.glob(pattern)}
    assert {p for p in op.PACK_DIR.rglob("*") if p.is_file()} <= declared
    assert "'agtoosa/workflow/packs'" in (REPO / "scripts" / "agtoosa.spec").read_text(encoding="utf-8")


def test_packs_install_from_a_built_wheel(tmp_path):
    # DEV-333 AC-5
    pytest.importorskip("setuptools", reason="building a wheel needs setuptools")
    src, site, work = tmp_path / "src", tmp_path / "site", tmp_path / "work"
    shutil.copytree(REPO / "agtoosa", src / "agtoosa", ignore=shutil.ignore_patterns("__pycache__"))
    for f in ("pyproject.toml", "README.md", "MANIFEST.in"):
        shutil.copy(REPO / f, src / f)
    code = "from setuptools import build_meta; build_meta.build_wheel('dist')"
    (src / "dist").mkdir()
    res = subprocess.run([sys.executable, "-c", code], cwd=src, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    assert res.returncode == 0, res.stderr
    with zipfile.ZipFile(next((src / "dist").glob("*.whl"))) as wheel:
        wheel.extractall(site)
    work.mkdir()
    for name in NAMES:
        _install(work, name, site)
        assert {p.name for p in (work / ".agtoosa" / "packs" / name / name).iterdir()} == FILES


def test_the_web_stack_preset_still_installs_its_parts(tmp_path):
    # DEV-333 AC-1
    rg.install(tmp_path, "web-stack", True)
    assert set(rg.installed(tmp_path)) == {"web-stack", "web", "api", "security"}


@pytest.mark.parametrize("name", ("ext-ml-pipeline", "ext-react-native", "preset-fullstack-ml"))
def test_ported_extensions_and_preset_write_every_listed_file(tmp_path, name):
    # DEV-333 AC-2
    _install(tmp_path, name, REPO)
    packs = tmp_path / ".agtoosa" / "packs"
    manifest = json.loads((op.PACK_DIR / name / "manifest.json").read_text(encoding="utf-8"))
    wanted = [name, *manifest.get("includes", [])]
    assert set(rg.installed(tmp_path)) == set(wanted)
    for pack in wanted:
        listed = json.loads((op.PACK_DIR / pack / "manifest.json").read_text(encoding="utf-8"))["files"]
        assert {p.name for p in (packs / pack / pack).iterdir()} == set(listed)


def test_the_ml_preset_includes_both_extensions():
    # DEV-333 AC-2
    assert op.PACKS["preset-fullstack-ml"]["includes"] == ["ext-ml-pipeline", "ext-react-native"]


def test_registry_list_names_every_pack_in_the_legacy_mapping(tmp_path):
    # DEV-333 AC-2
    section = (REPO / "docs" / "legacy-migration.md").read_text(encoding="utf-8").split("## Packs", 1)[1]
    mapped = {line.split("|")[2].strip().strip("`") for line in section.splitlines() if line.startswith("| `")}
    env = dict(os.environ, PYTHONPATH=str(REPO), PYTHONIOENCODING="utf-8")
    res = subprocess.run([sys.executable, "-m", "agtoosa", "registry", "list"], cwd=tmp_path, env=env, capture_output=True,
                         text=True, encoding="utf-8", timeout=120)
    listed = {line.split()[1] for line in res.stdout.splitlines() if line.strip()}
    assert mapped == set(op.PACKS) - {"web-stack"} and mapped <= listed
