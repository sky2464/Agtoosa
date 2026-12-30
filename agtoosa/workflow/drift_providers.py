"""Ways to measure drift since the frozen baseline (DEV-336). Built in only; nothing is loaded from outside the package.

``git-inventory`` asks git which files belong to the project: tracked files plus new ones git does not ignore. The
default comparison in ``baseline`` reads every file on disk, so build output and caches count there and not here.
"""

import datetime
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agtoosa.core import schema_check
from agtoosa.workflow import baseline as bl

REPORT = Path(".agtoosa") / "drift-report.json"
GIT_TIMEOUT = 60


def _git(root: Path, *argv: str, feed: str = "", allowed: tuple = (0,)) -> List[str]:
    try:
        res = subprocess.run(["git", "-C", str(root), *argv], input=feed.encode("utf-8", "surrogateescape"),
                             capture_output=True, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise bl.BaselineError(f"git could not list the files ({type(exc).__name__})") from exc
    if res.returncode not in allowed:
        raise bl.BaselineError("git-inventory needs a git repository")
    return [name for name in res.stdout.decode("utf-8", "surrogateescape").split("\0") if name]


def git_inventory(root: Path) -> Dict[str, List[str]]:
    base = bl.load(root)
    listed = {f for f in _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
              if not bl.SKIP.intersection(Path(f).parts)}
    now = {}
    for rel in listed:
        path = root / rel
        if path.is_symlink() or not path.is_file():
            continue
        try:
            now[rel] = hashlib.sha256(path.read_bytes()).hexdigest()[:20]
        except OSError:
            continue
    gone = sorted(f for f in base if f not in now and not (root / f).exists())
    if gone:  # deleting an ignored file is not drift; git check-ignore exits 1 when it matches nothing
        gone = sorted(set(gone) - set(_git(root, "check-ignore", "-z", "--stdin", feed="\0".join(gone) + "\0", allowed=(0, 1))))
    return {"added": sorted(set(now) - set(base)), "removed": gone,
            "changed": sorted(f for f in set(now) & set(base) if now[f] != base[f])}


PROVIDERS: Dict[str, Callable[[Path], Dict[str, List[str]]]] = {"git-inventory": git_inventory}


def assess_with(root: Path, provider: str, dependents: Optional[Callable[[str], List[str]]] = None) -> Dict[str, Any]:
    """The usual report, measured by ``provider``, with the fields that make a saved copy checkable."""
    if provider not in PROVIDERS:
        raise bl.BaselineError(f"unknown drift provider; expected one of {', '.join(PROVIDERS)}")
    report = bl.assess(root, dependents, PROVIDERS[provider](root))
    report.update(version=1, provider=provider, baseline_sha256=hashlib.sha256((root / bl.BASELINE).read_bytes()).hexdigest(),
                  assessed_at=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    return report


def save_report(root: Path, report: Dict[str, Any]) -> Path:
    schema_check.require_contract("drift-report", report)
    path = root / REPORT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path
