"""The release workflow must publish with trusted publishing only, and only for tags."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF = (ROOT / ".github" / "workflows" / "release-binaries.yml").read_text(encoding="utf-8")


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
