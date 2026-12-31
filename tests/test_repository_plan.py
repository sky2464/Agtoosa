"""The committed plan stays readable after parallel stories merge."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _no_repeated_keys(pairs):
    keys = [key for key, _ in pairs]
    assert len(keys) == len(set(keys)), "docs/plan/plan.json repeats a key"
    return dict(pairs)


def test_the_plan_file_is_valid_json_without_repeated_stories():
    text = (ROOT / "docs" / "plan" / "plan.json").read_text(encoding="utf-8")
    assert json.loads(text, object_pairs_hook=_no_repeated_keys)


def test_each_release_has_one_row():
    text = (ROOT / "docs" / "Master-Plan.md").read_text(encoding="utf-8")
    block = text.split("<!-- AGTOOSA_RELEASES_START -->")[1].split("<!-- AGTOOSA_RELEASES_END -->")[0]
    versions = re.findall(r"^\| (\d+\.\d+\.\d+) \|", block, re.M)
    assert versions and len(versions) == len(set(versions))
