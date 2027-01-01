import os
from pathlib import Path
import subprocess
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell")
def test_wrapper_and_collision(tmp_path):  # DEV-395 AC-5
    for cmd in ("update", "upgrade"):
        help_text = [subprocess.check_output([str(ROOT / "bin" / tool), cmd, "--help"], cwd=tmp_path)
                     for tool in ("ag", "agtoosa")]
        assert help_text[0] == help_text[1] and b"--confirm" in help_text[0]
    script = ROOT / "scripts/ag_shell_alias.sh"
    result = subprocess.run(["sh", "-c", 'ag() { echo mine; }; . "$1"; ag update', "sh", str(script)],
                            text=True, capture_output=True, check=True)
    assert "already exists" in result.stderr and result.stdout.strip() == "mine"
    # Use an isolated PATH and a fake CLI: a wrapper must preserve arguments and status.
    fake = tmp_path / "agtoosa"
    fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\nexit 7\n')
    fake.chmod(0o755)
    result = subprocess.run(["/bin/sh", "-c", '. "$1"; ag update --check --keep-legacy-ids', "sh", str(script)],
                            env={"PATH": str(tmp_path)}, text=True, capture_output=True)
    assert result.returncode == 7 and result.stdout.splitlines() == ["update", "--check", "--keep-legacy-ids"]
