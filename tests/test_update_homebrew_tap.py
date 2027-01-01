"""The public tap gets a formula only after its downloads match their checksums (DEV-406)."""

import importlib.util
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("update_homebrew_tap", ROOT / "scripts" / "update_homebrew_tap.py")
tap_script = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tap_script)

GOOD = "a" * 64


def formula(version, digest=GOOD, base=tap_script.DOWNLOADS):
    return (f'class Agtoosa < Formula\n  version "{version}"\n'
            f'      url "{base}v#{{version}}/agtoosa-v#{{version}}-linux-x86_64.tar.gz"\n      sha256 "{digest}"\nend\n')


@pytest.fixture
def tap(tmp_path, monkeypatch):
    for name in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{name}_NAME", "T")
        monkeypatch.setenv(f"GIT_{name}_EMAIL", "t@example.com")
    monkeypatch.setattr(tap_script, "sha256_of", lambda url: GOOD)
    bare, seed = tmp_path / "tap.git", tmp_path / "seed"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(seed)], check=True)
    (seed / "Formula").mkdir()
    (seed / "Formula/agtoosa.rb").write_bytes(formula("0.1.4").encode())
    for args in (["add", "-A"], ["commit", "-qm", "seed"], ["push", "-q", str(bare), "main"]):
        subprocess.run(["git", *args], cwd=seed, check=True)
    return bare


def published(bare):
    def out(*args):
        return subprocess.run(["git", *args], cwd=bare, check=True, capture_output=True).stdout
    return out("show", "main:Formula/agtoosa.rb"), int(out("rev-list", "--count", "main"))


def update(tmp_path, bare, text, version):
    path = tmp_path / "agtoosa.rb"
    path.write_bytes(text.encode())
    return tap_script.update(version, path, bare.as_uri())


def test_a_checked_formula_reaches_the_tap_once(tmp_path, tap):  # DEV-406 AC-1
    assert update(tmp_path, tap, formula("0.1.10"), "0.1.10") == "the tap now installs 0.1.10"
    assert published(tap) == (formula("0.1.10").encode(), 2)
    assert update(tmp_path, tap, formula("0.1.10"), "0.1.10") == "the tap already has 0.1.10"
    assert published(tap)[1] == 2


@pytest.mark.parametrize("text, version, reason", [
    (formula("0.1.5", "b" * 64), "0.1.5", "checksum mismatch"),
    (formula("0.1.5"), "0.1.6", "not 0.1.6"),
    (formula("0.1.3"), "0.1.3", "newer 0.1.4"),
    (formula("0.1.5", base="https://example.com/"), "0.1.5", "another place"),
    (formula("0.1.5").replace("sha256", "# sha256"), "0.1.5", "without a checksum"),
])
def test_a_doubtful_formula_never_reaches_the_tap(tmp_path, tap, text, version, reason):  # DEV-406 AC-2
    with pytest.raises(tap_script.TapError, match=reason):
        update(tmp_path, tap, text, version)
    assert published(tap) == (formula("0.1.4").encode(), 1)


def test_the_committed_formula_can_be_checked():  # DEV-406 AC-1
    assert len(tap_script.archives((ROOT / "Formula/agtoosa.rb").read_text(encoding="utf-8"))) == 3


def test_the_release_guide_updates_the_tap_last():  # DEV-406 AC-3
    guide = (ROOT / "docs/releasing.md").read_text(encoding="utf-8")
    assert guide.index("over `Formula/agtoosa.rb`") < guide.index("python scripts/update_homebrew_tap.py X.Y.Z")
    assert "needs the owner's approval" not in guide and "has approved" in guide
