"""DEV-324 Task 5.3 (AC-4): governance docs exist and the README links them and 5 translations."""

import re
import sys
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
GOVERNANCE = ["SECURITY.md", "SUPPORT.md", "RELEASING.md", "CODE_OF_CONDUCT.md", "VISION_VALUES.md"]
TRANSLATIONS = [f"docs/i18n/README.{lang}.md" for lang in ("fa", "zh", "es", "de", "ja")]
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")


def _local_links(path: Path):
    for target in LINK.findall(path.read_text(encoding="utf-8")):
        if not re.match(r"^[a-z]+:", target):
            yield target


@pytest.mark.parametrize("rel", GOVERNANCE + TRANSLATIONS)
def test_ac4_file_exists_and_is_not_empty(rel):
    """DEV-324 AC-4"""
    path = repo_root / rel
    assert path.is_file(), f"missing {rel}"
    assert len(path.read_text(encoding="utf-8").strip()) > 100


def test_ac4_readme_links_governance_and_translations():
    """DEV-324 AC-4"""
    links = set(_local_links(repo_root / "README.md"))
    for rel in GOVERNANCE + TRANSLATIONS:
        assert rel in links, f"README.md does not link {rel}"


@pytest.mark.parametrize("rel", ["README.md"] + GOVERNANCE + TRANSLATIONS)
def test_ac4_every_local_link_resolves(rel):
    """DEV-324 AC-4: fails on any missing file."""
    src = repo_root / rel
    broken = [t for t in _local_links(src) if not (src.parent / t).exists()]
    assert not broken, f"{rel} has broken links: {broken}"


def test_ac4_missing_file_is_detected(tmp_path):
    """DEV-324 AC-4: the checker itself reports a missing target."""
    doc = tmp_path / "README.md"
    doc.write_text("[gone](SUPPORT.md)", encoding="utf-8")
    assert [t for t in _local_links(doc) if not (tmp_path / t).exists()] == ["SUPPORT.md"]


INSTALL_COMMANDS = {
    "macOS / Linux": "install.sh | bash",
    "macOS / Linux, pinned": "install.sh | bash -s -- --ref v",
    "Windows": "install.ps1",
    "Windows, pinned": "install.ps1))) -Ref v",
}


def _missing_install_commands(text: str):
    return [name for name, command in INSTALL_COMMANDS.items() if command not in text]


@pytest.mark.parametrize("rel", ["README.md", "docs/install.md"])
def test_dev325_ac5_install_matrix_is_documented(rel):
    """DEV-325 AC-5"""
    assert _missing_install_commands((repo_root / rel).read_text(encoding="utf-8")) == []


def test_dev325_ac5_removing_one_command_is_detected():
    """DEV-325 AC-5"""
    text = (repo_root / "docs/install.md").read_text(encoding="utf-8")
    assert _missing_install_commands(text.replace("-Ref v", "-Version v")) == ["Windows, pinned"]
