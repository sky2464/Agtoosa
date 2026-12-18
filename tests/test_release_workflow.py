"""The release workflow must publish with trusted publishing only, and only for tags."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF = (ROOT / ".github" / "workflows" / "release-binaries.yml").read_text(encoding="utf-8")
MWF = (ROOT / ".github" / "workflows" / "marketplace-release.yml").read_text(encoding="utf-8")


def job(name: str) -> str:
    m = re.search(rf"^  {name}:\n(.*?)(?=^  [a-z-]+:\n|\Z)", WF, re.M | re.S)
    assert m, name
    return m.group(1)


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


def test_release_runs_after_pypi_and_builds_all_four_binaries():
    assert "publish-pypi" in job("publish-release")
    for target in ("darwin-arm64", "darwin-x86_64", "linux-x86_64", "windows-x86_64"):
        assert target in job("build-binaries")


def test_wheel_is_smoke_tested_and_metadata_is_publishable():
    assert "twine check" in job("build-pypi") and "agtoosa version" in job("build-pypi")
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "[project.urls]" in text and 'agtoosa = "agtoosa.cli.main:main"' in text


def test_readme_and_release_doc_describe_the_no_clone_install():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "uvx agtoosa" in readme and "pipx install agtoosa" in readme
    doc = (ROOT / "docs" / "releasing.md").read_text(encoding="utf-8")
    assert "release-binaries.yml" in doc and "Environment name: `pypi`" in doc


def test_marketplace_missing_tokens_report_skipped_not_success():
    assert "secrets.VSCE_PAT" in MWF and "secrets.OVSX_PAT" in MWF
    assert "skipped: VSCE_PAT secret is not configured" in MWF
    assert "skipped: OVSX_PAT secret is not configured" in MWF
    assert "GITHUB_STEP_SUMMARY" in MWF
    assert "|| echo" not in MWF  # a configured publish failure must fail the job
    assert "contents: read" in MWF.split("jobs:")[0]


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
