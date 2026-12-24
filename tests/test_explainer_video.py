"""The README explainer video matches its source (DEV-306)."""

import re
import struct
from pathlib import Path

from agtoosa.workflow import spec_drift

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "video" / "src" / "Explainer.tsx"
MP4 = ROOT / "docs" / "assets" / "agtoosa-explainer.mp4"
SCENES = ["intro", "graph", "spec", "board", "optimize", "how", "outro"]


def scene_seconds():
    block = re.search(r"const DUR = \{(.+?)\};", SOURCE.read_text(encoding="utf-8"), re.DOTALL).group(1)
    return {name: float(sec) for name, sec in re.findall(r"(\w+): S\(([\d.]+)\)", block)}


def mp4_seconds(path):
    """Length from the movie header box, so the test needs no video tools."""
    data = path.read_bytes()
    at = data.index(b"mvhd") + 4
    if data[at] == 1:
        timescale, duration = struct.unpack(">IQ", data[at + 20:at + 32])
    else:
        timescale, duration = struct.unpack(">II", data[at + 12:at + 20])
    return duration / timescale


def test_scenes_are_in_order():  # DEV-306 AC-1
    text = SOURCE.read_text(encoding="utf-8")
    assert re.findall(r"\{seq\(DUR\.(\w+),", text) == SCENES
    assert list(scene_seconds()) == SCENES
    steps = re.search(r"const HOW = \[(.+?)\n\];", text, re.DOTALL).group(1)
    assert re.findall(r"k: '(\w+)'", steps) == ["SCAN", "SPEC", "CONTEXT", "BUILD", "PROVE"]


def test_mp4_was_exported_from_this_source():  # DEV-306 AC-2
    assert abs(mp4_seconds(MP4) - sum(scene_seconds().values())) <= 0.5


def test_readme_links_the_video_and_states_its_length():  # DEV-306 AC-3
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "(docs/assets/agtoosa-explainer.gif)](docs/assets/agtoosa-explainer.mp4)" in readme
    assert "See it in under a minute" in readme
    assert mp4_seconds(MP4) < 60


def test_video_source_is_not_exempt_from_the_spec_check():  # DEV-306 AC-4
    allowlist = spec_drift.load_allowlist(ROOT)
    assert spec_drift.is_code_unit("video/src/Explainer.tsx", allowlist)
