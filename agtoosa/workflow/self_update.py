"""``agtoosa update``: install the newest GitHub release after checking its SHA-256 (DEV-337).

The checksum catches a damaged or swapped download. It is published beside the wheel and releases are not
signed, so it does not protect against a taken-over GitHub account.
"""

import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from agtoosa.core import install_source
from agtoosa.workflow import update_project

LATEST = "https://api.github.com/repos/sky2464/Agtoosa/releases/latest"
DOWNLOADS = "https://github.com/sky2464/Agtoosa/releases/download/"
TIMEOUT = 30
MAX_TEXT = 2 * 1024 * 1024
MAX_WHEEL = 100 * 1024 * 1024
_VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")

Opener = Callable[[str, int], bytes]  # (url, most bytes to accept) -> body


class UpdateError(RuntimeError):
    pass


@dataclass(frozen=True)
class Release:
    version: str
    wheel: str
    wheel_url: str
    checksum_url: str  # empty when the release has none


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise UpdateError("the download was redirected away from HTTPS; nothing was installed")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_bytes(url: str, limit: int) -> bytes:
    """Read an https URL, refusing a body over ``limit`` bytes."""
    if not url.startswith("https://"):
        raise UpdateError("updates are only downloaded over HTTPS")
    request = urllib.request.Request(url, headers={"User-Agent": "agtoosa-update"})
    try:
        with urllib.request.build_opener(_HttpsOnly).open(request, timeout=TIMEOUT) as resp:
            body = resp.read(limit + 1)
    except (urllib.error.URLError, OSError) as exc:
        raise UpdateError(f"could not download {url}: {exc}") from exc
    if len(body) > limit:
        raise UpdateError(f"{url} is larger than expected; nothing was installed")
    return body


def version_numbers(text: str) -> Tuple[int, int, int]:
    found = _VERSION.fullmatch(text.strip())
    if not found:
        raise UpdateError(f"'{text[:40]}' is not a version Agtoosa understands")
    return int(found[1]), int(found[2]), int(found[3])


def is_breaking(current: str, new: str) -> bool:
    """A higher major version, or a higher minor version while the major is 0."""
    old, fresh = version_numbers(current), version_numbers(new)
    return fresh[0] > old[0] or (fresh[0] == old[0] == 0 and fresh[1] > old[1])


def newest_release(opener: Opener) -> Release:
    try:
        data = json.loads(opener(LATEST, MAX_TEXT))
        tag = data["tag_name"]
        urls = {asset["name"]: asset["browser_download_url"] for asset in data["assets"]}
        version = ".".join(str(n) for n in version_numbers(tag))
    except (ValueError, KeyError, TypeError) as exc:
        raise UpdateError("GitHub's answer about the newest release could not be read") from exc
    wheel = f"agtoosa-{version}-py3-none-any.whl"
    expected = f"{DOWNLOADS}{tag}/{wheel}"
    if urls.get(wheel) != expected:
        raise UpdateError(f"release {version} has no {wheel} to install")
    checksum = f"{expected}.sha256"
    return Release(version, wheel, expected, checksum if urls.get(f"{wheel}.sha256") == checksum else "")


def _published_digest(release: Release, opener: Opener) -> str:
    """The recorded SHA-256, or "" when there is none that names this wheel."""
    if not release.checksum_url:
        return ""
    try:
        fields = opener(release.checksum_url, MAX_TEXT).decode("utf-8").split()
    except (UpdateError, UnicodeDecodeError):
        return ""
    ok = len(fields) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", fields[0]) and fields[1].lstrip("*") == release.wheel
    return fields[0].lower() if ok else ""


def download(release: Release, folder: Path, opener: Opener, allow_unverified: bool = False) -> Path:
    """Save the wheel in ``folder`` once its checksum matches. A wrong checksum is never accepted."""
    wanted = _published_digest(release, opener)
    if not wanted and not allow_unverified:
        raise UpdateError(f"release {release.version} has no checksum that could be read, so it was not installed. "
                          "To install it anyway: agtoosa update --allow-unverified")
    body = opener(release.wheel_url, MAX_WHEEL)
    if wanted and hashlib.sha256(body).hexdigest() != wanted:
        raise UpdateError(f"the download of {release.version} does not match its checksum, so it was not installed. Try again later")
    print("   • Checksum matches" if wanted else "   • ⚠️  Installing without a checksum, as you asked")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / release.wheel
    part = path.with_suffix(".part")
    part.write_bytes(body)
    part.replace(path)
    return path


def _installers(package: str) -> List[Tuple[str, List[str]]]:
    """The commands to try: the tool that installed this copy first."""
    commands = {"uv": ["uv", "tool", "install", "--force", package], "pipx": ["pipx", "install", "--force", package]}
    method = install_source.install_method()
    order = sorted(commands, key=lambda name: name != method)
    found = [(name, commands[name]) for name in order if shutil.which(name)]
    if not getattr(sys, "frozen", False):
        found.append(("pip", [sys.executable, "-m", "pip", "install", "--upgrade", package]))
    return found


def _is_source(root: Path) -> bool:
    project = root / "pyproject.toml"
    return project.is_file() and 'name = "agtoosa"' in project.read_text(encoding="utf-8", errors="ignore")


def _update_source(root: Path) -> int:
    print("   • This folder is Agtoosa's source. Pulling the latest commits...")
    if subprocess.run(["git", "pull"], cwd=root).returncode != 0:
        raise UpdateError("git pull failed, so nothing was reinstalled")
    pip = ["uv", "pip"] if shutil.which("uv") else [sys.executable, "-m", "pip"]
    if subprocess.run([*pip, "install", "-e", ".[full]"], cwd=root).returncode != 0:
        raise UpdateError("the new commits are here, but reinstalling them failed")
    print("✅ Agtoosa updated from this source folder")
    return 0


def run(root: Path, current: str, allow_unverified: bool = False, accept_breaking: bool = False,
        opener: Optional[Opener] = None, folder: Optional[Path] = None, *, check=False, confirm=False,
        yes=False, no_migrate=False, convert_ids=False, keep_legacy_ids=False, skip_case_fix=False,
        keep_legacy_hooks=False) -> int:
    """Update this copy; 0 when it is up to date afterwards. A blocked project never stops the tool itself (then 1)."""
    opener = opener or fetch_bytes
    print("Checking for AgToosa updates...")
    if confirm and yes:
        raise UpdateError("--yes conflicts with --confirm")
    source = _is_source(root)
    if not check and source and install_source.install_method() not in ("uv", "pipx"):
        print(f"Source checkout ({current}): pull and reinstall; no project migration")
        if confirm and not update_project.consent():
            raise UpdateError("cancelled before changes")
        return _update_source(root)

    release = newest_release(opener)
    newer = version_numbers(release.version) > version_numbers(current)
    breaking = newer and is_breaking(current, release.version)
    if newer or check:  # DEV-408 AC-2: an up-to-date copy is reported once, at the end
        print(f"Installed: {current}; latest: {release.version}; breaking: {'yes' if breaking else 'no'}")
    options = dict(convert_ids=convert_ids, keep_legacy_ids=keep_legacy_ids,
                   skip_case_fix=skip_case_fix, keep_legacy_hooks=keep_legacy_hooks)
    skip = no_migrate or source or (newer and allow_unverified)
    if skip:
        why = "--no-migrate" if no_migrate else "source checkout" if source else "unverified install"
        print(f"Project not checked ({why}).")
    try:
        found = update_project.NOTHING if skip else update_project.inspect(root, options)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        found = {**update_project.NOTHING, "blockers": [{"path": "", "problem": str(exc), "fix": "review it, or use --no-migrate"}]}
    blocked = bool(found["blockers"])
    pending = [] if blocked else found["operations"]
    if not skip:
        update_project.summary(found)
    if check:
        if breaking:
            print("Requires --accept-breaking")
        if newer and not release.checksum_url:
            print("No published checksum; verified installation blocked")
        return 1 if blocked else 0
    if breaking and not accept_breaking:
        raise UpdateError(f"{release.version} may need changes in your projects (you have {current}), so it was not installed. "
                          f"Read {DOWNLOADS.replace('download/', 'tag/')}v{release.version} and then run: "
                          "agtoosa update --accept-breaking")
    if blocked and not newer:
        raise UpdateError(f"Nothing to install: you have {current}. The project is unchanged until the blockers above are fixed; "
                          "--no-migrate leaves it alone")
    if confirm and (newer or pending) and not update_project.consent():
        raise UpdateError("cancelled before changes")
    if not newer:
        print(f"✅ Nothing to install: you have {current}, and the newest release is {release.version}")
        if pending:
            try:
                update_project.apply_checked(root, pending, options)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                raise UpdateError(f"Tool remains at {current}; {exc}. Run agtoosa update --check.") from exc
        return 0
    print(f"   • Downloading {release.version} (you have {current})")
    extras = install_source.installed_extras()
    if extras:
        print(f"   • Keeping optional extras: {', '.join(extras)}")
    # Kept after the install: uv and pipx record this path and read it again when they rebuild the tool.
    folder = folder or Path.home() / ".agtoosa" / "releases"
    wheel = download(release, folder, opener, allow_unverified)
    package = install_source.package_spec(extras, source=wheel.resolve().as_uri())
    for name, command in _installers(package):
        print(f"   • Installing with {name}...")
        if subprocess.run(command).returncode == 0:
            for old in folder.glob("agtoosa-*.whl"):
                if old != wheel:
                    old.unlink(missing_ok=True)
            print(f"✅ AgToosa updated to {release.version}")
            if pending:
                try:
                    update_project.installed(root, release.version, pending, options)
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    raise UpdateError(str(exc)) from exc
            if blocked:
                print("❌ The project was not migrated and none of its files changed. "
                      f"Run agtoosa migrate legacy with {release.version} to see what blocks it now.")
            return 1 if blocked else 0
    # No remote-script fallback: piping an unverified script into a shell is unsafe.
    raise UpdateError("the update could not be installed. Review the installer and run it yourself: "
                      "https://github.com/sky2464/Agtoosa/blob/main/install.sh (or install.ps1 on Windows)")
