"""How this copy of Agtoosa was installed, and the command that reinstalls it (DEV-346).

Agtoosa is published on GitHub only, so ``pip install 'agtoosa[grammars]'`` would look for a package
that is not ours. Every install hint and ``agtoosa update`` build their command here instead, and keep
the optional extras that are already installed.
"""

import json
import re
import sys
from importlib import metadata
from pathlib import Path
from typing import Iterable, List, Optional, Tuple
from urllib.parse import urlparse
from urllib.request import url2pathname

REPO_URL = "git+https://github.com/sky2464/Agtoosa.git"
NOT_KEPT = ("dev",)  # for working on Agtoosa itself, never part of an installed tool
_REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_EXTRA = re.compile(r"extra\s*==\s*['\"]([^'\"]+)['\"]")


def install_method(prefix: str = "", frozen: Optional[bool] = None) -> str:
    """``uv``, ``pipx``, ``pip`` or ``standalone`` (a downloaded binary or Homebrew, which cannot take extras)."""
    where = (prefix or sys.prefix).replace("\\", "/").lower() + "/"
    if getattr(sys, "frozen", False) if frozen is None else frozen:
        return "standalone"
    if "/uv/tools/" in where:
        return "uv"
    if "/pipx/" in where:
        return "pipx"
    return "standalone" if "/cellar/agtoosa/" in where else "pip"


def _has_package(name: str) -> bool:
    try:
        metadata.version(name)
        return True
    except metadata.PackageNotFoundError:
        return False


def _own_package() -> Optional[metadata.Distribution]:
    """This copy's package details, or None.

    Inside a source checkout a leftover ``agtoosa.egg-info`` is found first and does not say how the copy
    was installed, so the details written by the installer win.
    """
    found = list(metadata.distributions(name="agtoosa"))
    return next((d for d in found if d.read_text("direct_url.json")), found[0] if found else None)


def _requirements() -> List[str]:
    package = _own_package()
    return (package.requires or []) if package else []


def installed_extras() -> Tuple[str, ...]:
    """The optional extras whose packages are all present in this environment."""
    wanted: dict = {}
    for line in _requirements():
        name, extra = _REQUIREMENT.match(line), _EXTRA.search(line)
        if name and extra:
            wanted.setdefault(extra.group(1), []).append(name.group(1))
    return tuple(sorted(extra for extra, names in wanted.items()
                        if extra not in NOT_KEPT and all(_has_package(n) for n in names)))


def package_spec(extras: Iterable[str] = (), source: str = REPO_URL) -> str:
    """What an installer is given: the source, naming the extras when there are any."""
    names = ",".join(sorted(set(extras)))
    return f"agtoosa[{names}] @ {source}" if names else source


def _editable_checkout() -> Optional[Path]:
    """The source folder when this is an editable install, so a hint never replaces it."""
    package = _own_package()
    try:
        record = json.loads((package.read_text("direct_url.json") if package else None) or "{}")
    except ValueError:
        return None
    if not record.get("dir_info", {}).get("editable"):
        return None
    return Path(url2pathname(urlparse(record.get("url", "")).path))


def install_hint(extra: str) -> str:
    """One command a person can paste to add ``extra`` to this copy without losing the others."""
    method = install_method()
    if method == "standalone":
        return f'uv tool install --force "{package_spec([extra])}"'
    checkout = _editable_checkout() if method == "pip" else None
    if checkout:
        return f'{_python()} -m pip install -e "{checkout}[{extra}]"'
    spec = package_spec([*installed_extras(), extra])
    if method == "pip":
        return f'{_python()} -m pip install --upgrade "{spec}"'
    return f'{"uv tool" if method == "uv" else "pipx"} install --force "{spec}"'


def _python() -> str:
    return f'"{sys.executable}"' if " " in sys.executable else sys.executable
