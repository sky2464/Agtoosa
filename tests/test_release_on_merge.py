"""DEV-420: main tags and releases only when the version changes."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import release_on_merge as rom  # noqa: E402

GREEN = {name: "success" for name in rom.WORKFLOWS}
WF = (ROOT / ".github/workflows/release-on-merge.yml").read_text(encoding="utf-8")
RELEASE = (ROOT / ".github/workflows/release-binaries.yml").read_text(encoding="utf-8")


def test_a_new_version_is_tagged_and_released():
    # DEV-420 AC-1
    assert rom.decide("0.1.9", "0.1.8", False, GREEN) == {"action": "tag", "tag": "v0.1.9", "reason": "v0.1.9 is new and CI passed"}
    assert "branches: [main]" in WF and "workflow_run" in WF
    assert 'git push origin "refs/tags/$TAG"' in WF
    assert "uses: ./.github/workflows/release-binaries.yml" in WF and "tag: ${{ needs.tag.outputs.tag }}" in WF
    assert "workflow_call:" in RELEASE and "|| inputs.tag != ''" in RELEASE
    assert "tag_name: ${{ env.RELEASE_TAG }}" in RELEASE


def test_no_version_change_means_no_tag():
    # DEV-420 AC-2
    assert rom.decide("0.1.8", "0.1.8", False, GREEN)["action"] == "skip"
    assert rom.decide(None, "0.1.8", False, GREEN)["action"] == "skip"
    red = {**GREEN, "pytest.yml": "failure"}
    assert rom.decide("0.1.9", "0.1.8", False, red)["action"] == "skip"
    assert "github.event.workflow_run.conclusion == 'success'" in WF


def test_an_existing_tag_is_never_recreated():
    # DEV-420 AC-3
    result = rom.decide("0.1.9", "0.1.8", True, GREEN)
    assert result["action"] == "skip" and "never recreated" in result["reason"]
    assert "cancel-in-progress: false" in WF
    assert not re.search(r"push .*(--force|-f\b)|tag .*-f\b|--delete", WF)


def test_version_is_read_from_pyproject():
    # DEV-420 AC-1
    assert rom.version_of('[project]\nname = "x"\nversion = "1.2.3"\n') == "1.2.3"
    assert rom.version_of("nothing") is None
