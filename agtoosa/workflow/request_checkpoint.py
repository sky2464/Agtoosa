"""Where the last verified step of a request ended, kept locally so another session can go on (DEV-416).

Only fixed fields are stored: identifiers, hashes and a next action from a short list. No conversation, no
commands, nothing a later session would execute. A record that does not check out is ignored.
"""

import datetime
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path, PureWindowsPath
from typing import Any, Dict, Iterable, List, Optional, Tuple

from agtoosa.core.security import redact_secrets

PATH = Path(".agtoosa") / "request-checkpoint.json"
SCHEMA = 1
NEXT = ("edit", "verify", "reconcile", "ship")
OPS = ("commit", "pr", "tag", "idea")
OP_STATES = ("done", "pending", "unknown")
TASK = re.compile(r"^(DEV-\d+[a-z]?)?(?: Task \d+(?:\.\d+)?)?$")
KEY = re.compile(r"^[A-Za-z0-9._/#-]{1,100}$")


class CheckpointError(ValueError):
    pass


def _git(root: Path, *args: str) -> str:
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


def state_of(root: Path) -> Dict[str, str]:
    """This worktree, its branch and commit, and a hash of everything changed but not committed."""
    root = root.resolve()
    digest = hashlib.sha256(_git(root, "diff", "HEAD").encode("utf-8", "replace"))
    for rel in sorted(filter(None, _git(root, "ls-files", "-z", "--others", "--exclude-standard").split("\0"))):
        path = root / rel
        if not rel.startswith(".agtoosa/") and path.is_file():
            digest.update(rel.encode("utf-8", "replace") + hashlib.sha256(path.read_bytes()).digest())
    return {"worktree": hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:16],
            "branch": _git(root, "rev-parse", "--abbrev-ref", "HEAD").strip(),
            "commit": _git(root, "rev-parse", "HEAD").strip(), "inputs": digest.hexdigest()}


def _target(root: Path) -> Path:
    target = root.resolve() / PATH
    if not target.parent.resolve().is_relative_to(root.resolve()) or target.is_symlink():
        raise CheckpointError("the checkpoint folder leads outside the project")
    return target


def save(root: Path, next_action: str, task: str = "", evidence: Iterable[str] = (),
         operations: Iterable[Tuple[str, str, str]] = ()) -> Dict[str, Any]:
    """Replace the checkpoint in one step, so an interrupted write leaves the previous complete one."""
    if next_action not in NEXT:
        raise CheckpointError(f"next action must be one of: {', '.join(NEXT)}")
    if not TASK.match(task):
        raise CheckpointError("task must look like 'DEV-1 Task 1.1'")
    refs = []
    for ref in evidence:
        if PureWindowsPath(ref).anchor or ".." in PureWindowsPath(ref).parts or redact_secrets(ref) != ref or not KEY.match(ref):
            raise CheckpointError(f"evidence must be a plain path inside the project: {redact_secrets(ref)[:60]}")
        refs.append(ref)
    ops: List[Dict[str, str]] = []
    for kind, key, state in operations:
        if kind not in OPS or state not in OP_STATES or not KEY.match(key) or redact_secrets(key) != key:
            raise CheckpointError("an operation needs a known kind, a plain key and a known state")
        ops.append({"kind": kind, "key": key, "state": state})
    record = {"schema": SCHEMA, **state_of(root), "task": task, "next": next_action, "evidence": refs, "operations": ops,
              "at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    target = _target(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f"{target.name}.{os.getpid()}.tmp")
    partial.write_text(json.dumps(record) + "\n", encoding="utf-8")
    os.replace(partial, target)
    return record


def load(root: Path) -> Tuple[Optional[Dict[str, Any]], str]:
    """The checkpoint of this worktree, or None and why it cannot be used."""
    try:
        target = _target(root)
        if not target.is_file():
            return None, "no checkpoint"
        record = json.loads(target.read_text(encoding="utf-8"))
        valid = (record["schema"] == SCHEMA and record["next"] in NEXT and TASK.match(record["task"])
                 and all(o["kind"] in OPS and o["state"] in OP_STATES and KEY.match(o["key"]) for o in record["operations"])
                 and all(isinstance(record[k], str) for k in ("worktree", "branch", "commit", "inputs")))
    except (OSError, ValueError, KeyError, TypeError):
        return None, "the checkpoint is damaged"
    if not valid:
        return None, "the checkpoint is damaged"
    if record["worktree"] != state_of(root)["worktree"]:
        return None, "the checkpoint belongs to another folder"
    return record, ""


def recorded(record: Optional[Dict[str, Any]], kind: str, key: str) -> bool:
    """True when this effect already happened, so it must not be repeated."""
    return any(o["kind"] == kind and o["key"] == key and o["state"] == "done" for o in (record or {}).get("operations", []))
