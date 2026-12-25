"""Find the commit a branch started from, and download it when this clone does not have it (DEV-317).

CI checks out only the latest commit by default, so the base branch and the shared history are often
missing. The fetch talks to the repository's own remote, only when Git cannot answer without it.
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

FETCH_SECONDS = 120
RETRY_SECONDS = 300  # a failed download is not repeated within one command, but a daemon may try again
RELATIVE = re.compile(r"[~^:]|@\{|^(?:HEAD|@|[0-9a-f]{7,64})$")

_failed: Dict[Tuple[str, str], Tuple[float, str]] = {}


class ChangeBase(NamedTuple):
    """``commit`` is the merge base. ``reason`` says why there is none; both are empty outside Git."""

    commit: str
    reason: str
    ref: str  # the name Git knows the base by, which can be origin/main when "main" was asked for


def _ask_git(root: Path, *argv: str) -> Optional[str]:
    try:
        res = subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=60)
    except (subprocess.SubprocessError, OSError):
        return None
    return res.stdout.strip() if res.returncode == 0 else None


def _remote_branch(root: Path, base_ref: str) -> Tuple[str, str]:
    """(remote, branch) for a ref. The branch is empty for a commit id or a ref such as HEAD~1."""
    remotes = (_ask_git(root, "remote") or "").splitlines()
    home = "origin" if "origin" in remotes else (remotes[0] if len(remotes) == 1 else "")
    if RELATIVE.search(base_ref):
        return home, ""
    name = re.sub(r"^refs/(?:remotes|heads)/", "", base_ref)
    owner = next((r for r in sorted(remotes, key=len, reverse=True) if name.startswith(f"{r}/")), "")
    remote, branch = (owner, name[len(owner) + 1:]) if owner else (home, name)
    return (remote, branch) if _ask_git(root, "check-ref-format", f"refs/heads/{branch}") is not None else (remote, "")


def _merge_base(root: Path, names: List[str]) -> Tuple[str, str]:
    for name in names:
        commit = _ask_git(root, "merge-base", name, "HEAD")
        if commit:
            return commit, name
    return "", ""


def _stop(proc: "subprocess.Popen[bytes]") -> None:
    """End the fetch and the ssh or https helper it started. SIGTERM first, so Git removes its lock files."""
    for sig in (signal.SIGTERM, getattr(signal, "SIGKILL", signal.SIGTERM)):
        try:
            os.killpg(proc.pid, sig) if hasattr(os, "killpg") else proc.kill()
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
            return
        except subprocess.TimeoutExpired:
            continue


def _fetch(root: Path, argv: List[str]) -> str:
    """Run one quiet fetch that can neither ask a question nor run a hook. Return "" or what went wrong."""
    cmd = ["git", "-c", f"core.hooksPath={os.devnull}", "-c", "gc.auto=0", "-c", "maintenance.auto=false",
           "fetch", "--quiet", "--no-tags", "--no-prune", "--no-recurse-submodules", *argv]
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    try:
        proc = subprocess.Popen(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return "Git could not be started"
    try:
        return "" if proc.wait(timeout=FETCH_SECONDS) == 0 else "the download failed"
    except subprocess.TimeoutExpired:
        _stop(proc)
        return f"the download took longer than {FETCH_SECONDS} seconds"
    except BaseException:
        _stop(proc)
        raise


def find_change_base(root: Path, base_ref: str) -> ChangeBase:
    """The merge base of ``base_ref`` and HEAD, after one download if that is what it takes."""
    root = Path(root).resolve()
    if _ask_git(root, "rev-parse", "--is-inside-work-tree") != "true":
        return ChangeBase("", "", base_ref)
    if base_ref.startswith("-"):
        return ChangeBase("", f"'{base_ref}' is not a branch or commit", base_ref)
    if _ask_git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}") is None:
        return ChangeBase("", "this repository has no commit yet", base_ref)

    remote, branch = _remote_branch(root, base_ref)
    names = [base_ref] + ([f"refs/remotes/{remote}/{branch}"] if remote and branch else [])
    commit, name = _merge_base(root, names)
    if commit:
        return ChangeBase(commit, "", name)

    shallow = _ask_git(root, "rev-parse", "--is-shallow-repository") == "true"
    known = any(_ask_git(root, "rev-parse", "--verify", "--quiet", f"{n}^{{commit}}") for n in names)
    if known and not shallow:
        return ChangeBase("", f"'{base_ref}' and this branch share no history", base_ref)
    if not remote or not (branch or shallow):
        return ChangeBase("", f"'{base_ref}' does not exist here and there is nothing to download it from", base_ref)

    argv = (["--unshallow"] if shallow else []) + [remote]
    if branch:
        argv.append(f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}")
    key = (str(root), base_ref)
    when, why = _failed.get(key, (0.0, ""))
    if not why or time.monotonic() - when > RETRY_SECONDS:
        print(f"ℹ️  Downloading missing history from '{remote}' to compare with '{base_ref}'.", file=sys.stderr)
        why = _fetch(root, argv)
        commit, name = _merge_base(root, names)
        if commit:
            _failed.pop(key, None)
            return ChangeBase(commit, "", name)
        why = why or f"'{base_ref}' and this branch share no history"
        _failed[key] = (time.monotonic(), why)
    what = f"branch '{branch}' of '{remote}'" if branch else f"the history of '{remote}'"
    by_hand = " ".join(["git fetch", *argv])
    return ChangeBase("", f"{what} is needed, but {why}. Run by hand: {by_hand}", base_ref)
