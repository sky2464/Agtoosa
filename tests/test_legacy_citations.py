"""Pinned and corrected legacy design citations in ported specs (DEV-264)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "docs" / "specs"
PIN = "https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/"
INTAKE = "docs/updates/issue-intake-2026-12-14.md"


def _spec(story: str) -> Path:
    return next(SPECS.glob(f"spec-{story}-*.md"))


def test_delivered_port_specs_link_their_pinned_legacy_spec():
    for n in range(180, 197):
        path = _spec(f"DEV-{n}")
        text = path.read_text(encoding="utf-8")
        assert f"{PIN}docs/archived/spec-DEV-{n}.md" in text
        assert "private repository" not in text and "not available" not in text


def test_ported_intake_specs_cite_the_tracker_intake():
    for n in range(202, 225):
        text = _spec(f"DEV-{n}").read_text(encoding="utf-8")
        assert "no spec file for this story" in text
        assert f"{PIN}{INTAKE}" in text


def test_source_lines_use_pinned_legacy_paths():
    for n in range(225, 243):
        source = next(line for line in _spec(f"DEV-{n}").read_text(encoding="utf-8").splitlines()
                      if line.startswith("**Source:**"))
        assert PIN in source


def test_dev_233_uses_the_legacy_tiers_and_platforms():
    text = _spec("DEV-233").read_text(encoding="utf-8")
    for term in ("Install-tested", "Render-tested", "Scenario-tested", "Cursor", "Claude Code",
                 "Codex / OpenCode", "GitHub Copilot", "VS Code", "Windsurf", "Gemini"):
        assert term in text
    assert "plus OpenCode" not in text


def test_external_references_are_removed_or_pinned():
    pinned = "https://github.com/addyosmani/agent-skills/tree/1f66d57a5e1b041b11e49a8cdca275aa472f0131"
    for path in SPECS.glob("spec-DEV-*.md"):
        if path.name.startswith("spec-DEV-264-"):
            continue
        text = path.read_text(encoding="utf-8")
        assert "conductor" not in text.lower()
        assert "sectoosa" not in text.lower()
        if "agent-skills" in text:
            assert pinned in text


def test_no_spec_contains_the_stale_legacy_note():
    for path in SPECS.glob("spec-DEV-*.md"):
        text = path.read_text(encoding="utf-8")
        assert "private repository" not in text
        assert "not available" not in text
        assert "original legacy spec" not in text
