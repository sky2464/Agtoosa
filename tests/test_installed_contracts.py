"""Smoke-test a real wheel outside the checkout, with no index or project install in the test runner."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

from agtoosa import __version__


def test_offline_installed_entry_points(tmp_path):
    # DEV-376 AC-1: isolate build outputs, installation, imports and the indexed project.
    repo = Path(__file__).resolve().parents[1]
    src = tmp_path / "source"
    src.mkdir()
    for name in ("pyproject.toml", "README.md"):
        shutil.copy2(repo / name, src)
    shutil.copytree(repo / "agtoosa", src / "agtoosa", ignore=shutil.ignore_patterns("__pycache__"))
    env = {key: value for key, value in os.environ.items() if not key.startswith(("PYTHON", "PIP_"))}
    env.update(PYTHONUTF8="1", PIP_NO_INDEX="1", PIP_CONFIG_FILE=os.devnull)
    project = tmp_path / "project spaces"
    project.mkdir()

    def run(*args, cwd=project, code=0):
        result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, encoding="utf-8", timeout=120)
        assert result.returncode == code, (result.stdout, result.stderr)
        return result.stdout

    # Allow user-site build tools without putting the source directory on sys.path.
    run(sys.executable, "-P", "-X", "utf8", "-c",
        "from setuptools.build_meta import build_wheel; build_wheel('dist')", cwd=src)
    wheel, = (src / "dist").glob("*.whl")
    prefix = tmp_path / "env"
    venv.EnvBuilder(with_pip=True).create(prefix)
    windows = os.name == "nt"
    scripts = prefix / ("Scripts" if windows else "bin")
    python = scripts / ("python.exe" if windows else "python")
    cli = scripts / ("agtoosa.exe" if windows else "agtoosa")
    run(python, "-I", "-m", "pip", "install", "--no-index", "--no-deps", str(wheel))
    assert run(cli, "--version").strip() == f"agtoosa {__version__}"
    assert json.loads(run(python, "-I", "-m", "agtoosa", "version", "--json"))["version"] == __version__
    (project / "shop.py").write_text("def checkout(): return 1\n", encoding="utf-8")
    run(cli, "graph", "build")
    symbols = json.loads(run(cli, "graph", "symbols", "shop.py", "--json"))
    assert [symbol["name"] for symbol in symbols] == ["checkout"]
    assert json.loads(run(cli, "telemetry", "heatmap", "--top", "20", "--json")) == []
    run(cli, "build", "--dispatch", code=1)
    run(cli, "graph", "not-a-command", code=2)
