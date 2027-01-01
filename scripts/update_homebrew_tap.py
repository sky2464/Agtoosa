#!/usr/bin/env python3
"""Put the committed Homebrew formula into the public tap, after checking every download (DEV-406).

    python scripts/update_homebrew_tap.py 0.1.5

Each archive the formula names is downloaded and compared with its checksum first. Nothing is pushed on
a mismatch, for an older version than the tap has, or when the tap is already up to date.
"""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import List, Tuple
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
TAP = "https://github.com/sky2464/homebrew-agtoosa.git"
DOWNLOADS = "https://github.com/sky2464/Agtoosa/releases/download/"


class TapError(Exception):
    """The tap must not be updated."""


def formula_version(text: str) -> str:
    found = re.findall(r'^\s*version "(\d+\.\d+\.\d+)"$', text, re.M)
    if len(found) != 1:
        raise TapError("the formula does not name one X.Y.Z version")
    return found[0]


def archives(text: str) -> List[Tuple[str, str]]:
    """Every (URL, SHA-256) pair in the formula."""
    version = formula_version(text)
    pairs = [(url.replace("#{version}", version), digest)
             for url, digest in re.findall(r'^\s*url "([^"]+)"\n\s*sha256 "([0-9a-f]{64})"$', text, re.M)]
    if not pairs or len(pairs) != len(re.findall(r"^\s*url\b", text, re.M)):
        raise TapError("the formula has a download without a checksum")
    for url, _ in pairs:
        if not url.startswith(f"{DOWNLOADS}v{version}/"):
            raise TapError(f"the formula downloads from another place: {url}")
    return pairs


def sha256_of(url: str) -> str:
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=120) as response:
        for block in iter(lambda: response.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def git(folder: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, text=True, timeout=300)


def update(version: str, formula: Path, tap: str = TAP) -> str:
    """Check the formula, then commit and push it to the tap. Returns what happened."""
    content = formula.read_bytes()
    text = content.decode("utf-8")
    if formula_version(text) != version:
        raise TapError(f"{formula.name} is for {formula_version(text)}, not {version}")
    for url, expected in archives(text):
        if sha256_of(url) != expected:
            raise TapError(f"checksum mismatch: {url}")
    with tempfile.TemporaryDirectory(prefix="agtoosa-tap-") as directory:
        clone = Path(directory) / "tap"
        git(Path(directory), "-c", "core.autocrlf=false", "clone", "--quiet", "--depth", "1", tap, str(clone))
        target = clone / "Formula" / "agtoosa.rb"
        if target.exists():
            if target.read_bytes() == content:
                return f"the tap already has {version}"
            current = formula_version(target.read_text(encoding="utf-8"))
            if [int(n) for n in current.split(".")] > [int(n) for n in version.split(".")]:
                raise TapError(f"the tap already has the newer {current}")
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(content)
        git(clone, "add", "Formula/agtoosa.rb")
        git(clone, "commit", "--quiet", "-m", f"feat: install AgToosa {version} from the GitHub release")
        git(clone, "push", "--quiet", "origin", "HEAD")
    return f"the tap now installs {version}"


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("version", help="the published version, X.Y.Z")
    args = parser.parse_args()
    try:
        print(update(args.version, ROOT / "Formula" / "agtoosa.rb"))
    except subprocess.CalledProcessError as exc:
        print(f"tap not updated: {(exc.stderr or str(exc)).strip()}", file=sys.stderr)
        return 1
    except (TapError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"tap not updated: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
