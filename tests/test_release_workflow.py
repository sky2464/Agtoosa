"""The release workflows must publish only from tags, with checked versions and honest skips."""

import hashlib
import json
import os
import re
import subprocess
import sys
import textwrap
import tomllib
from pathlib import Path

from agtoosa import __version__
from agtoosa.mcp.server import MCPServer

ROOT = Path(__file__).resolve().parent.parent
WF = (ROOT / ".github" / "workflows" / "release-binaries.yml").read_text(encoding="utf-8")
MWF = (ROOT / ".github" / "workflows" / "marketplace-release.yml").read_text(encoding="utf-8")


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


def run_verify_version(tmp_path: Path, tag: str, pyproject: str = "1.0.0", package: str = "1.0.0"):
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname = "agtoosa"\nversion = "{pyproject}"\n', encoding="utf-8"
    )
    (tmp_path / "agtoosa").mkdir(exist_ok=True)
    (tmp_path / "agtoosa" / "__init__.py").write_text(
        f'__version__ = "{package}"\n', encoding="utf-8"
    )
    script = heredoc(step_run(WF, "Compare tag, pyproject.toml and agtoosa.__version__"))
    env = {**os.environ, "GITHUB_REF": f"refs/tags/{tag}"}
    return subprocess.run(
        [sys.executable, "-"], input=script, text=True, cwd=tmp_path, env=env, capture_output=True
    )


def run_marketplace_credentials(tmp_path: Path, event: str, ref: str, vsce: str = "", ovsx: str = ""):
    call_dir = tmp_path / f"call-{len(list(tmp_path.iterdir()))}"
    call_dir.mkdir()
    output = call_dir / "github_output.txt"
    summary = call_dir / "github_summary.md"
    env = {
        **os.environ,
        "EVENT_NAME": event,
        "REF": ref,
        "VSCE_PAT": vsce,
        "OVSX_PAT": ovsx,
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(summary),
    }
    script = step_run(MWF, "Check marketplace credentials")
    result = subprocess.run(["bash", "-c", script], cwd=tmp_path, env=env, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    outputs = dict(line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines() if "=" in line)
    return outputs, summary.read_text(encoding="utf-8")


def release_assets(version: str = "1.0.0") -> list[str]:
    return [
        f"agtoosa-v{version}-darwin-arm64.tar.gz",
        f"agtoosa-v{version}-darwin-x86_64.tar.gz",
        f"agtoosa-v{version}-linux-x86_64.tar.gz",
        f"agtoosa-v{version}-windows-x86_64.zip",
        f"agtoosa-{version}-py3-none-any.whl",
        f"agtoosa-{version}.tar.gz",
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


def test_pypi_uses_trusted_publishing_without_stored_secrets():
    pub = job("publish-pypi")
    assert "pypa/gh-action-pypi-publish" in pub and "id-token: write" in pub
    assert "environment:" in pub and "name: pypi" in pub
    assert "secrets." not in WF and "password:" not in WF and "PYPI_API_TOKEN" not in WF


def test_only_tags_publish_and_version_is_checked_first():
    assert "startsWith(github.ref, 'refs/tags/v')" in job("publish-pypi")
    assert "startsWith(github.ref, 'refs/tags/v')" in job("publish-release")
    assert "needs: verify-version" in job("build-pypi") and "needs: verify-version" in job("build-binaries")
    assert "contents: read" in WF.split("jobs:")[0]
    # AC-3: workflow_dispatch must not reach either publishing job.
    for name in ("publish-pypi", "publish-release"):
        condition = re.search(r"^    if: (.*)$", job(name), re.M)
        assert condition and "github.event_name == 'push'" in condition.group(1)
        assert "workflow_dispatch" not in condition.group(1)


def test_version_mismatch_fails_and_publishes_nothing(tmp_path):
    # AC-1: matching tag passes; tag or package mismatch exits non-zero.
    assert run_verify_version(tmp_path, "v1.0.0").returncode == 0
    mismatch = run_verify_version(tmp_path, "v1.0.1")
    assert mismatch.returncode != 0 and "version mismatch" in (mismatch.stdout + mismatch.stderr)
    package_mismatch = run_verify_version(tmp_path, "v1.0.0", package="0.9.9")
    assert package_mismatch.returncode != 0 and "version mismatch" in (
        package_mismatch.stdout + package_mismatch.stderr
    )
    # Publishing depends on the version gate, so a failed check cannot upload artifacts.
    assert "needs: [verify-version, build-pypi, build-binaries]" in job("publish-pypi")
    assert "needs: [verify-version, build-pypi, build-binaries, build-vsix]" in job("publish-release")


def test_pypi_publishing_is_opt_in_via_repository_variable():
    assert "vars.PUBLISH_PYPI == 'true'" in job("publish-pypi")


def test_github_release_runs_without_pypi_and_attaches_all_four_binaries_and_vsix():
    release = job("publish-release")
    assert "publish-pypi" not in release
    for target in ("darwin-arm64", "darwin-x86_64", "linux-x86_64", "windows-x86_64"):
        assert target in job("build-binaries")
    vsix = job("build-vsix")
    assert "scripts/build_extension.py" in vsix and "dist/*.vsix" in vsix
    assert "publish-release" not in job("build-vsix")


def test_release_asset_list_and_checksums(tmp_path):
    # AC-2: all four binaries plus wheel, sdist and checksums are verified and attached.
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
    Path(str(target) + ".sha256").write_text("0" * 64 + "  " + target.name + "\n", encoding="utf-8")
    script = heredoc(step_run(WF, "Verify release archives and checksums"))
    env = {**os.environ, "GITHUB_REF_NAME": "v1.0.0"}
    tampered = subprocess.run(
        [sys.executable, "-"], input=script, text=True, cwd=bad_checksum_dir, env=env, capture_output=True
    )
    assert tampered.returncode != 0 and "checksum mismatch" in (tampered.stdout + tampered.stderr)

    release = job("publish-release")
    assert "scripts/generate_homebrew_formula.py" in release and "--dist-dir final_assets" in release
    assert "Formula/agtoosa.rb" in release and "final_assets/*" in release
    assert "PLACEHOLDER_" in release


def test_wheel_is_smoke_tested_and_metadata_is_publishable():
    assert "twine check" in job("build-pypi") and "agtoosa version" in job("build-pypi")
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "[project.urls]" in text and 'agtoosa = "agtoosa.cli.main:main"' in text


def test_readme_and_release_doc_describe_the_no_clone_install():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "uvx agtoosa" in readme and "pipx install agtoosa" in readme
    assert "python -m pip install agtoosa" in readme
    assert "agtoosa.agtoosa-vscode" in readme and "docs/releasing.md" in readme
    doc = (ROOT / "docs" / "releasing.md").read_text(encoding="utf-8")
    assert "release-binaries.yml" in doc and "Environment name: `pypi`" in doc
    for needle in ("marketplace-release.yml", "VSCE_PAT", "OVSX_PAT", "Open VSX",
                   "workflow_dispatch", "owner-gated", "Formula/agtoosa.rb"):
        assert needle in doc, needle


def test_version_strings_are_aligned_across_release_surfaces():
    # AC-5: pyproject, package, MCP server and extension versions move together.
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    extension = json.loads((ROOT / "extension" / "package.json").read_text(encoding="utf-8"))
    server = MCPServer(ROOT)
    init = server.handle_message({"id": 1, "method": "initialize", "params": {}})
    assert init is not None
    assert pyproject["project"]["version"] == __version__ == extension["version"]
    assert init["result"]["serverInfo"]["version"] == __version__


def test_marketplace_missing_tokens_report_skipped_not_success():
    assert "secrets.VSCE_PAT" in MWF and "secrets.OVSX_PAT" in MWF
    assert "skipped: VSCE_PAT secret is not configured" in MWF
    assert "skipped: OVSX_PAT secret is not configured" in MWF
    assert "GITHUB_STEP_SUMMARY" in MWF
    assert "|| echo" not in MWF  # a configured publish failure must fail the job
    assert "contents: read" in MWF.split("jobs:")[0]


def test_marketplace_credentials_guards(tmp_path):
    # AC-4: manual runs publish nothing, even with tokens configured.
    outputs, summary = run_marketplace_credentials(
        tmp_path, "workflow_dispatch", "refs/tags/v1.0.0", vsce="vsce-token", ovsx="ovsx-token"
    )
    assert outputs["publish"] == "false"
    assert outputs["vsce"] == "skipped: manual run publishes nothing"
    assert outputs["ovsx"] == "skipped: manual run publishes nothing"
    assert "skipped: manual run publishes nothing" in summary

    # Tags without tokens skip each marketplace and say so in the summary.
    outputs, summary = run_marketplace_credentials(tmp_path, "push", "refs/tags/v1.0.0")
    assert outputs["publish"] == "true"
    assert outputs["vsce"] == "skipped: VSCE_PAT secret is not configured"
    assert outputs["ovsx"] == "skipped: OVSX_PAT secret is not configured"
    assert "skipped: VSCE_PAT secret is not configured" in summary
    assert "skipped: OVSX_PAT secret is not configured" in summary

    # A configured token enables only its own marketplace.
    outputs, _ = run_marketplace_credentials(
        tmp_path, "push", "refs/tags/v1.0.0", vsce="vsce-token"
    )
    assert (outputs["publish"], outputs["vsce"], outputs["ovsx"]) == (
        "true",
        "configured",
        "skipped: OVSX_PAT secret is not configured",
    )


def test_marketplace_publishes_only_on_tags_when_the_matching_token_is_configured():
    assert "workflow_dispatch:" in MWF
    assert 'if [ "$EVENT_NAME" = "push" ] && [[ "$REF" == refs/tags/v* ]]; then' in MWF
    assert "skipped: manual run publishes nothing" in MWF
    assert "npx -y @vscode/vsce publish --packagePath dist/*.vsix -p \"$VSCE_PAT\"" in MWF
    assert "npx -y ovsx publish dist/*.vsix -p \"$OVSX_PAT\"" in MWF
    publish_steps = [step for step in MWF.split("- name: ") if step.startswith(("Publish to VS Code", "Publish to Open VSX"))]
    assert len(publish_steps) == 2
    for step in publish_steps:
        assert "steps.credentials.outputs.publish == 'true'" in step
        assert "steps.credentials.outputs.vsce == 'configured'" in step or "steps.credentials.outputs.ovsx == 'configured'" in step
