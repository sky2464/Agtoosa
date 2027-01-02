"""The release workflows must publish only from tags, to GitHub only, with checked versions."""

import hashlib
import json
import os
import re
import subprocess
import sys
import textwrap
import tomllib
from pathlib import Path

import pytest

from agtoosa import __version__
from agtoosa.mcp.server import MCPServer

ROOT = Path(__file__).resolve().parent.parent
WF = (ROOT / ".github" / "workflows" / "release-binaries.yml").read_text(encoding="utf-8")


def job(name: str) -> str:
    m = re.search(rf"^  {name}:\n(.*?)(?=^  [a-z-]+:\n|\Z)", WF, re.M | re.S)
    assert m, name
    return m.group(1)


def step_run(workflow: str, step_name: str) -> str:
    """Return the dedented shell script of a named workflow step."""
    lines = workflow.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == f"- name: {step_name}":
            j = i + 1
            while j < len(lines) and lines[j].lstrip().startswith("run: |") is False:
                j += 1
            assert j < len(lines), step_name
            base_indent = len(lines[j]) - len(lines[j].lstrip())
            block = []
            j += 1
            while j < len(lines):
                current = lines[j]
                if current.strip() and len(current) - len(current.lstrip()) <= base_indent:
                    break
                block.append(current)
                j += 1
            return textwrap.dedent("\n".join(block)) + "\n"
    raise AssertionError(f"step not found: {step_name}")


def heredoc(script: str, marker: str = "PY") -> str:
    m = re.search(rf"<<'?{marker}'?\n(.*?)\n{marker}\s*$", script, re.M | re.S)
    assert m, f"missing {marker} heredoc"
    return textwrap.dedent(m.group(1)) + "\n"


SURFACES = ("extension/package.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json",
            "gemini-extension.json")


def run_verify_version(tmp_path: Path, tag: str, pyproject: str = "1.0.0", package: str = "1.0.0", stale=""):
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname = "agtoosa"\nversion = "{pyproject}"\n', encoding="utf-8"
    )
    (tmp_path / "agtoosa").mkdir(exist_ok=True)
    (tmp_path / "agtoosa" / "__init__.py").write_text(
        f'__version__ = "{package}"\n', encoding="utf-8"
    )
    for name in SURFACES:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"version": "0.9.9" if name == stale else pyproject}), encoding="utf-8")
    server = tmp_path / "agtoosa/mcp/server.py"
    server.parent.mkdir(exist_ok=True)
    reply = {"result": {"serverInfo": {"version": "0.9.9" if stale == "MCP" else pyproject}}}
    server.write_text("class MCPServer:\n    def __init__(self, root): pass\n"
                      f"    def handle_message(self, request): return {reply!r}\n", encoding="utf-8")
    script = heredoc(step_run(WF, "Compare tag, pyproject.toml and agtoosa.__version__"))
    env = {**os.environ, "GITHUB_REF": f"refs/tags/{tag}"}
    return subprocess.run(
        [sys.executable, "-B", "-"], input=script, text=True, cwd=tmp_path, env=env, capture_output=True
    )


@pytest.mark.parametrize("surface", [*SURFACES, "MCP"])
def test_release_refuses_each_stale_surface(tmp_path, surface):  # DEV-375 AC-2
    result = run_verify_version(tmp_path, "v1.0.0", stale=surface)
    assert result.returncode and "version mismatch" in result.stderr and surface in result.stderr


def test_ci_evidence_must_be_the_latest_main_push_at_the_tag(monkeypatch):  # DEV-375 AC-2
    title = "Require successful main CI on the tagged commit"
    script = heredoc(step_run(WF, title))
    release = job("publish-release")
    assert "actions: read" in release and release.index(title) < release.index("softprops/action-gh-release")
    sha = "a" * 40
    green = dict(head_sha=sha, event="push", head_branch="main", status="completed",
                 conclusion="success", run_number=1)
    monkeypatch.setenv("GITHUB_REPOSITORY", "org/repo")
    urls = []
    pages = [{"workflow_runs": []}, {"workflow_runs": [green]}]

    def output(cmd, **kwargs):
        if cmd[0] == "git":
            assert cmd[2] == "HEAD^{commit}"
            return sha
        assert "--paginate" in cmd and "--slurp" in cmd
        assert "head_sha=" + sha in cmd[-1]
        urls.append(cmd[-1])
        return json.dumps(pages)

    monkeypatch.setattr(subprocess, "check_output", output)
    exec(script, {})
    for workflow in ("pytest.yml", "agtoosa-ci-gate.yml", "agtoosa-verify.yml", "ci.yml"):
        assert any(f"/{workflow}/runs?" in url for url in urls)
    for runs in ([], [dict(green, head_sha="b" * 40)], [dict(green, event="pull_request")],
                 [dict(green, head_branch="topic")], [green, dict(green, run_number=2, conclusion="failure")],
                 [dict(green, status="in_progress")]):
        pages[:] = [{"workflow_runs": runs}]
        with pytest.raises(SystemExit, match="missing successful"):
            exec(script, {})


def test_formula_must_point_to_the_exact_archives(tmp_path):  # DEV-375 AC-2
    result, assets = run_release_asset_check(tmp_path, release_assets())
    assert result.returncode == 0
    formula = tmp_path / "Formula/agtoosa.rb"
    formula.parent.mkdir()
    subprocess.run([sys.executable, str(ROOT / "scripts/generate_homebrew_formula.py"),
                    "--version", "1.0.0", "--dist-dir", str(assets), "--output", str(formula)], check=True)
    title = "Verify generated formula against staged archives"
    assert WF.index(title) < WF.index("softprops/action-gh-release")
    script = heredoc(step_run(WF, title))
    original = formula.read_text(encoding="utf-8")
    for value, valid in ((original, True), (original.replace("1.0.0", "0.9.0"), False),
                         (original.replace("darwin-arm64", "darwin-x86_64"), False),
                         (original.replace('sha256 "', 'sha256 "0', 1), False)):
        formula.write_text(value, encoding="utf-8")
        check = subprocess.run([sys.executable, "-"], input=script, cwd=tmp_path, capture_output=True,
                               text=True, env={**os.environ, "GITHUB_REF_NAME": "v1.0.0"})
        assert (check.returncode == 0) == valid, check.stderr


def release_assets(version: str = "1.0.0") -> list[str]:
    return [
        f"agtoosa-v{version}-darwin-arm64.tar.gz",
        f"agtoosa-v{version}-linux-x86_64.tar.gz",
        f"agtoosa-v{version}-windows-x86_64.zip",
        f"agtoosa-{version}-py3-none-any.whl",
        f"agtoosa-{version}.tar.gz",
        "agtoosa-explainer.gif",
        f"agtoosa-vscode-{version}.vsix",
    ]


def run_release_asset_check(tmp_path: Path, names: list[str], version: str = "1.0.0"):
    assets = tmp_path / "final_assets"
    assets.mkdir()
    for name in names:
        (assets / name).write_bytes(f"contents of {name}".encode())
    script = heredoc(step_run(WF, "Verify release archives and checksums"))
    env = {**os.environ, "GITHUB_REF_NAME": f"v{version}"}
    return subprocess.run(
        [sys.executable, "-"], input=script, text=True, cwd=tmp_path, env=env, capture_output=True
    ), assets


@pytest.mark.parametrize("tag, package", [("1.0.0-alpha", "1.0.0a0"), ("1.0.0-beta.2", "1.0.0b2"),
                                         ("1.0.0-rc.1", "1.0.0rc1")])
def test_python_only_normalizes_prerelease_filenames(tmp_path, tag, package):  # DEV-375 AC-2
    names = [name.replace(f"agtoosa-{tag}", f"agtoosa-{package}") for name in release_assets(tag)]
    result, _ = run_release_asset_check(tmp_path, names, tag)
    assert result.returncode == 0, result.stderr
    wrong = tmp_path / "wrong"
    wrong.mkdir()
    stale = [name.replace(package, "0.9.0") if name.endswith(".whl") else name for name in names]
    result, _ = run_release_asset_check(wrong, stale, tag)
    assert result.returncode != 0 and "missing release assets" in result.stderr


def test_nothing_is_published_to_a_package_registry():
    # DEV-170 AC-3: releases are GitHub assets only.
    assert "pypa/gh-action-pypi-publish" not in WF and "publish-pypi" not in WF
    assert "uv publish" not in WF and "twine upload" not in WF
    assert "id-token: write" not in WF and "secrets." not in WF and "password:" not in WF


def test_only_tags_publish_and_version_is_checked_first():
    assert "startsWith(github.ref, 'refs/tags/v')" in job("publish-release")
    assert "needs: verify-version" in job("build-dist") and "needs: verify-version" in job("build-binaries")
    assert "contents: read" in WF.split("jobs:")[0]
    # DEV-170 AC-3: workflow_dispatch must not reach the publishing job.
    condition = re.search(r"^    if: (.*)$", job("publish-release"), re.M)
    assert condition and "github.event_name == 'push'" in condition.group(1)
    assert "workflow_dispatch" not in condition.group(1)


def test_version_mismatch_fails_and_publishes_nothing(tmp_path):
    # DEV-170 AC-1: matching tag passes; tag or package mismatch exits non-zero.
    assert run_verify_version(tmp_path, "v1.0.0").returncode == 0
    mismatch = run_verify_version(tmp_path, "v1.0.1")
    assert mismatch.returncode != 0 and "version mismatch" in (mismatch.stdout + mismatch.stderr)
    package_mismatch = run_verify_version(tmp_path, "v1.0.0", package="0.9.9")
    assert package_mismatch.returncode != 0 and "version mismatch" in (
        package_mismatch.stdout + package_mismatch.stderr
    )
    # Publishing depends on the version gate, so a failed check cannot upload artifacts.
    assert "needs: [verify-version, build-dist, build-binaries, build-vsix]" in job("publish-release")


def test_github_release_attaches_all_four_binaries_and_vsix():  # DEV-424 AC-1
    assert "darwin-x86_64" not in job("build-binaries") and "macos-15-intel" not in WF
    release = job("publish-release")
    for target in ("darwin-arm64", "linux-x86_64", "windows-x86_64"):
        assert target in job("build-binaries")
    vsix = job("build-vsix")
    assert "scripts/build_extension.py" in vsix and "dist/*.vsix" in vsix
    assert "publish-release" not in job("build-vsix")


def test_changed_windows_archive_fails_its_original_checksum(tmp_path):
    # DEV-351 AC-4
    result, assets = run_release_asset_check(tmp_path, release_assets())
    assert result.returncode == 0, result.stderr
    archive = assets / "agtoosa-v1.0.0-windows-x86_64.zip"
    checksum = Path(str(archive) + ".sha256")
    assert checksum.read_bytes().split()[0] == hashlib.sha256(archive.read_bytes()).hexdigest().encode()
    # Match build_standalone's LF sidecars even when the fixture generator runs on Windows.
    for sidecar in assets.glob("*.sha256"):
        sidecar.write_bytes(sidecar.read_bytes().replace(b"\r\n", b"\n"))
    archive.write_bytes(archive.read_bytes() + b"changed")
    check = subprocess.run(
        [sys.executable, "-"], input=heredoc(step_run(WF, "Verify release archives and checksums")),
        text=True, cwd=tmp_path, env={**os.environ, "GITHUB_REF_NAME": "v1.0.0"}, capture_output=True,
    )
    assert check.returncode != 0 and f"checksum mismatch for {archive.name}" in check.stderr


def test_release_asset_list_and_checksums(tmp_path):
    # DEV-170 AC-2: all three binaries plus wheel, sdist and checksums are verified and attached.
    result, assets = run_release_asset_check(tmp_path, release_assets())
    assert result.returncode == 0, result.stderr
    for name in release_assets():
        archive = assets / name
        checksum = Path(str(archive) + ".sha256")
        assert checksum.is_file()
        assert checksum.read_text(encoding="utf-8").split()[0] == hashlib.sha256(
            archive.read_bytes()
        ).hexdigest()

    missing_dir = tmp_path / "missing"
    missing_dir.mkdir()
    missing_result, _ = run_release_asset_check(missing_dir, release_assets()[:-1])
    assert missing_result.returncode != 0 and "missing release assets" in (
        missing_result.stdout + missing_result.stderr
    )

    bad_checksum_dir = tmp_path / "bad_checksum"
    bad_checksum_dir.mkdir()
    bad_result, bad_assets = run_release_asset_check(bad_checksum_dir, release_assets())
    assert bad_result.returncode == 0
    target = bad_assets / "agtoosa-v1.0.0-darwin-arm64.tar.gz"
    Path(str(target) + ".sha256").write_text("0" * 64 + "  " + target.name + "\n", encoding="utf-8", newline="\n")
    script = heredoc(step_run(WF, "Verify release archives and checksums"))
    env = {**os.environ, "GITHUB_REF_NAME": "v1.0.0"}
    tampered = subprocess.run(
        [sys.executable, "-"], input=script, text=True, cwd=bad_checksum_dir, env=env, capture_output=True
    )
    assert tampered.returncode != 0 and "checksum mismatch" in (tampered.stdout + tampered.stderr)

    # v0.0.5 shipped a CRLF checksum for Windows that `shasum -c` could not read.
    target = bad_assets / "agtoosa-v1.0.0-windows-x86_64.zip"
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    Path(str(target) + ".sha256").write_bytes(f"{digest}  {target.name}\r\n".encode())
    (bad_assets / "agtoosa-v1.0.0-darwin-arm64.tar.gz.sha256").unlink()
    crlf = subprocess.run(
        [sys.executable, "-"], input=script, text=True, cwd=bad_checksum_dir, env=env, capture_output=True
    )
    assert crlf.returncode != 0 and "Windows line endings" in crlf.stderr
    assert 'newline="\\n"' in (ROOT / "scripts" / "build_standalone.py").read_text(encoding="utf-8")

    release = job("publish-release")
    assert "scripts/generate_homebrew_formula.py" in release and "--dist-dir final_assets" in release
    assert "Formula/agtoosa.rb" in release and "final_assets/*" in release
    assert "PLACEHOLDER_" in release


def test_wheel_is_smoke_tested_and_metadata_is_valid():
    assert "twine check" in job("build-dist") and "agtoosa version" in job("build-dist")
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "[project.urls]" in text and 'agtoosa = "agtoosa.cli.main:main"' in text


def test_readme_and_release_doc_describe_the_no_clone_install():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "releases/latest" in readme and "pipx install git+https" in readme
    assert "docs/releasing.md" in readme
    doc = (ROOT / "docs" / "releasing.md").read_text(encoding="utf-8")
    assert "release-binaries.yml" in doc and "not published to PyPI" in doc
    assert "marketplace-release.yml" not in doc and "_PAT" not in doc
    for needle in ("VS Code Marketplace or Open VSX", "code --install-extension", "workflow_dispatch", "owner-gated", "Formula/agtoosa.rb"):
        assert needle in doc, needle


def test_version_strings_are_aligned_across_release_surfaces():
    # DEV-170 AC-5: pyproject, package, MCP server and extension versions move together.
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    extension = json.loads((ROOT / "extension" / "package.json").read_text(encoding="utf-8"))
    server = MCPServer(ROOT)
    init = server.handle_message({"id": 1, "method": "initialize", "params": {}})
    assert init is not None
    assert pyproject["project"]["version"] == __version__ == extension["version"]
    assert init["result"]["serverInfo"]["version"] == __version__


def test_no_workflow_publishes_the_extension_to_a_marketplace():
    # DEV-170 AC-4: the VSIX is a GitHub Release asset only.
    workflows = sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
    assert workflows
    for path in workflows:
        text = path.read_text(encoding="utf-8")
        for needle in ("vsce publish", "ovsx publish", "VSCE_PAT", "OVSX_PAT"):
            assert needle not in text, f"{path.name}: {needle}"


def test_release_docs_and_ship_gate_name_three_binaries():  # DEV-424 AC-2, AC-5
    from agtoosa.workflow.ship_phase import REQUIRED_ASSETS
    assert "darwin-x86_64" not in REQUIRED_ASSETS and "darwin-arm64" in REQUIRED_ASSETS
    docs = (ROOT / "docs/releasing.md").read_text(encoding="utf-8")
    assert "three binary" in docs and "x86_64," not in docs.split("Binaries")[1].split("\n")[0]
