"""Pinned, checksum-checked installs and the bootstrap shims (DEV-325).

Proof map:
- DEV-325 AC-1: test_ac1_install_ps1_pins_checks_and_refuses
- DEV-325 AC-2: test_ac2_install_sh_pins_checks_and_refuses
- DEV-325 AC-3: test_ac3_bootstrap_sh_passes_the_ref_on, test_ac3_bootstrap_ps1_passes_the_ref_on
"""

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BASH = shutil.which("bash") if os.name != "nt" else None
PWSH = shutil.which("pwsh") or (shutil.which("powershell") if os.name == "nt" else None)
REF = "v9.9.9"
WHEEL = "agtoosa-9.9.9-py3-none-any.whl"


def _release(tmp_path: Path, checksum: str = "good") -> str:
    """A local copy of a release: ``<base>/<ref>/<wheel>`` plus its ``.sha256``."""
    folder = tmp_path / "releases" / REF
    folder.mkdir(parents=True)
    body = b"not really a wheel"
    (folder / WHEEL).write_bytes(body)
    digest = hashlib.sha256(body).hexdigest() if checksum == "good" else "0" * 64
    if checksum != "missing":
        (folder / f"{WHEEL}.sha256").write_text(f"{digest}  {WHEEL}\n", encoding="utf-8")
    return (tmp_path / "releases").as_uri()


def _env(base: str, tmp_path: Path) -> dict:
    env = dict(os.environ, AGTOOSA_RELEASE_BASE=base, HOME=str(tmp_path / "home"), USERPROFILE=str(tmp_path / "home"))
    (tmp_path / "home").mkdir(exist_ok=True)
    return env


def _sh(script: str, args: list, env: dict, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run([BASH, str(ROOT / script), *args], env=env, cwd=cwd, capture_output=True, text=True,
                          timeout=120)


def _ps(script: str, args: list, env: dict, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File", str(ROOT / script), *args], env=env,
                          cwd=cwd, capture_output=True, text=True, timeout=180)


def _check_refusals(run, ref_flag: str, tmp_path: Path) -> None:
    good = _release(tmp_path / "good")
    out = run([ref_flag, REF, "-DryRun" if ref_flag == "-Ref" else "--dry-run"], _env(good, tmp_path), tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "SHA-256 verified" in out.stdout and "Nothing was installed" in out.stdout and WHEEL in out.stdout
    dry = "-DryRun" if ref_flag == "-Ref" else "--dry-run"
    unknown = run([ref_flag, "v0.0.0", dry], _env(good, tmp_path), tmp_path)
    assert unknown.returncode == 3 and "No release v0.0.0" in unknown.stdout
    for kind, code, words in (("missing", 4, "has no"), ("bad", 4, "Checksum mismatch")):
        base = _release(tmp_path / kind, kind)
        # No dry run: a refused wheel must stop before anything is installed or removed.
        out = run([ref_flag, REF], _env(base, tmp_path), tmp_path)
        assert out.returncode == code and words in out.stdout, out.stdout + out.stderr
        assert "Nothing was installed" in out.stdout
        assert not (tmp_path / "home" / ".agtoosa").exists()
    bad_ref = run([ref_flag, "main", dry], _env(good, tmp_path), tmp_path)
    assert bad_ref.returncode == 2
    insecure = run([ref_flag, REF, dry], _env("http://example.invalid/r", tmp_path), tmp_path)
    assert insecure.returncode == 2 and "HTTPS" in insecure.stdout


@pytest.mark.skipif(BASH is None, reason="bash is not available")
def test_ac2_install_sh_pins_checks_and_refuses(tmp_path):
    # DEV-325 AC-2
    _check_refusals(lambda args, env, cwd: _sh("install.sh", args, env, cwd), "--ref", tmp_path)


@pytest.mark.skipif(PWSH is None, reason="PowerShell is not available")
def test_ac1_install_ps1_pins_checks_and_refuses(tmp_path):
    # DEV-325 AC-1
    _check_refusals(lambda args, env, cwd: _ps("install.ps1", args, env, cwd), "-Ref", tmp_path)


@pytest.mark.skipif(BASH is None, reason="bash is not available")
def test_ac3_bootstrap_sh_passes_the_ref_on(tmp_path):
    # DEV-325 AC-3
    env = _env(_release(tmp_path), tmp_path)
    env["AGTOOSA_INSTALLER_URL"] = (ROOT / "install.sh").as_uri()
    out = _sh("bootstrap.sh", ["--ref", REF, "--dry-run", "--legacy-flag"], env, tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "Release:" in out.stdout and REF in out.stdout and "SHA-256 verified" in out.stdout
    unknown = _sh("bootstrap.sh", ["--ref=v0.0.0", "--dry-run"], env, tmp_path)
    assert "No release v0.0.0" in unknown.stdout


@pytest.mark.skipif(PWSH is None, reason="PowerShell is not available")
def test_ac3_bootstrap_ps1_passes_the_ref_on(tmp_path):
    # DEV-325 AC-3
    env = _env(_release(tmp_path), tmp_path)
    env["AGTOOSA_INSTALLER_URL"] = (ROOT / "install.ps1").as_uri()
    out = _ps("bootstrap.ps1", ["-Ref", REF, "-DryRun"], env, tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "Release:" in out.stdout and REF in out.stdout and "SHA-256 verified" in out.stdout


def test_ac3_shims_no_longer_ignore_the_ref():
    # DEV-325 AC-3
    for name in ("bootstrap.sh", "bootstrap.ps1"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "DEV-325" in text and "are ignored." not in text.split("other legacy")[0]


if __name__ == "__main__":  # pragma: no cover
    sys.exit(pytest.main([__file__, "-q"]))
