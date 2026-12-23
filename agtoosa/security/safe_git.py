"""Safe cloning of repositories we do not own: URL allow rules and a git invocation that runs nothing.

Residual risk (see docs/threat-model-approvals.md): the host is resolved here and again by git, so a
DNS answer that changes between the two is not caught. Use ``allowed_hosts`` to pin hosts where that matters.
"""

import ipaddress
import os
import re
import socket
import subprocess
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

ALLOWED_SCHEMES = {"https", "ssh"}
_SAFE_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/+-]{0,199}$")
_SCP_LIKE = re.compile(r"^(?P<user>[A-Za-z0-9._-]+)@(?P<host>[A-Za-z0-9.-]+):(?P<path>(?!/)[^\s]+)$")

Resolver = Callable[[str], Sequence[str]]


class UnsafeCloneUrl(ValueError):
    """The clone URL points somewhere the scanner will not go."""


def _resolve(host: str) -> List[str]:
    try:
        return sorted({info[4][0] for info in socket.getaddrinfo(host, None)})
    except OSError as exc:
        raise UnsafeCloneUrl(f"cannot resolve host {host!r}") from exc


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def parse_clone_url(url: str) -> Tuple[str, str]:
    """Return (scheme, host) or raise UnsafeCloneUrl. Only https and ssh (including scp-like) are accepted."""
    text = (url or "").strip()
    if not text or text.startswith("-") or any(ch in text for ch in "\x00\r\n\t "):
        raise UnsafeCloneUrl("empty or option-like clone URL")
    match = _SCP_LIKE.match(text)
    if match:
        return "ssh", match.group("host").lower()
    parts = urlsplit(text)
    scheme = parts.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise UnsafeCloneUrl(f"scheme {scheme or '(none)'!r} is not allowed; use https or ssh")
    if parts.password:
        raise UnsafeCloneUrl("credentials in the URL are not allowed")
    host = (parts.hostname or "").lower()
    if not host:
        raise UnsafeCloneUrl("clone URL has no host")
    return scheme, host


def check_clone_url(
    url: str,
    allowed_hosts: Optional[Iterable[str]] = None,
    resolver: Optional[Resolver] = None,
) -> str:
    """Validate a clone URL and return its host. Refuses private, loopback, link-local and reserved targets."""
    _, host = parse_clone_url(url)
    if allowed_hosts is not None and host not in {h.lower() for h in allowed_hosts}:
        raise UnsafeCloneUrl(f"host {host!r} is not in the allowed list")
    try:
        addresses = [str(ipaddress.ip_address(host))]
    except ValueError:
        addresses = list((resolver or _resolve)(host))
    if not addresses:
        raise UnsafeCloneUrl(f"cannot resolve host {host!r}")
    for address in addresses:
        if not _is_public(address):
            raise UnsafeCloneUrl(f"host {host!r} resolves to a non-public address")
    return host


def check_ref(ref: str) -> str:
    """A branch or tag name that cannot be read as an option or escape the ref namespace."""
    if not _SAFE_REF.match(ref or "") or ".." in ref or ref.endswith((".lock", "/", ".")):
        raise UnsafeCloneUrl(f"ref {ref!r} is not a plain branch or tag name")
    return ref


def safe_git_args(*args: str) -> List[str]:
    """git with hooks, filters, fsmonitor, helper protocols and symlink checkout turned off."""
    return [
        "git",
        "-c", f"core.hooksPath={os.devnull}",
        "-c", "core.fsmonitor=false",
        "-c", "core.symlinks=false",
        "-c", "protocol.allow=never",
        "-c", "protocol.https.allow=always",
        "-c", "protocol.ssh.allow=always",
        "-c", "filter.lfs.process=",
        "-c", "filter.lfs.smudge=",
        "-c", "filter.lfs.required=false",
        "-c", "submodule.recurse=false",
        "-c", "transfer.fsckObjects=true",
        *args,
    ]


def safe_git_env(base: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    env = dict(os.environ if base is None else base)
    for key in [k for k in env if k.startswith("GIT_") and k not in {"GIT_SSH_COMMAND", "GIT_SSH"}]:
        env.pop(key)
    env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "https:ssh", "GIT_LFS_SKIP_SMUDGE": "1"})
    return env


def safe_clone(
    url: str,
    target: Path,
    timeout: int = 300,
    allowed_hosts: Optional[Iterable[str]] = None,
    resolver: Optional[Resolver] = None,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
    ref: Optional[str] = None,
) -> bool:
    """Shallow clone with no checkout hooks. Returns False when git fails; raises UnsafeCloneUrl for a refused URL or ref."""
    check_clone_url(url, allowed_hosts, resolver)
    branch = ["--branch", check_ref(ref)] if ref else []
    cmd = safe_git_args("clone", "--depth", "1", "--no-tags", "--single-branch", "--no-recurse-submodules", *branch, "--", url, str(target))
    try:
        done = runner(cmd, env=safe_git_env(), check=False, timeout=timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def safe_pull(target: Path, timeout: int = 300, runner: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> bool:
    """Fast-forward an existing clone with the same hardening (no post-merge hook can run)."""
    cmd = safe_git_args("-C", str(target), "pull", "--ff-only", "--no-recurse-submodules")
    try:
        done = runner(cmd, env=safe_git_env(), check=False, timeout=timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0
