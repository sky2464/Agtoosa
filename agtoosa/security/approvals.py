"""Signed, content-bound approval records (DEV-243).

An approval is a signed record bound to ``story``, ``phase`` and the SHA-256 of the content that
was approved, and it is *verified* on every read, so a hand-written file, a copied record or an
edited spec all fail. The CLI records a spec approval for any caller (the approver name defaults
to git user.name or the OS user); the human-only identity check still applies to deploy,
maintenance, checkpoint, override and protected memory actions.

Design rules:

* Identity can only go down. Environment variables may mark a caller as an agent; no variable can
  ever promote a caller to human.
* The signing key lives outside the workspace (user config dir, mode 0600) and its location cannot
  be redirected by an environment variable the caller controls.
* Remaining bypasses are listed in ``docs/threat-model-approvals.md``; this module does not claim
  to stop a process that already runs as the same OS user and reads the key.
"""

import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from agtoosa.security import policy

SCHEMA = 1
APPROVALS_DIR = Path(".agtoosa") / "approvals"
PHASES = ("spec", "ship")

HUMAN = "human"
AGENT = "agent"
HOOK = "hook"
TAMPERED = ("bad_record", "bad_signature", "wrong_binding")
MADE_BY = ("terminal", "studio", "agent")

# Presence of any of these marks the process as running inside an agent host.
AGENT_ENV_MARKERS = (
    "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID", "CODEX_SANDBOX", "CODEX_HOME_SESSION",
    "GEMINI_CLI", "CURSOR_AGENT", "AIDER_AGENT", "AGTOOSA_AGENT_SESSION", "CI", "GITHUB_ACTIONS",
)


class ApprovalError(ValueError):
    pass


def _key_path() -> Path:
    """Fixed location; deliberately not overridable from the environment (tests patch this)."""
    return Path.home() / ".config" / "agtoosa" / "approval.key"


def caller_identity(*, from_hook: bool = False) -> str:
    """Classify the caller as ``human``, ``agent`` or ``hook``.

    Human requires a real TTY on stdin and stdout and no agent marker in the environment.
    Setting or unsetting variables can only lower trust, never raise it.
    """
    if from_hook:
        return HOOK
    if any(os.environ.get(name) for name in AGENT_ENV_MARKERS):
        return AGENT
    try:
        if sys.stdin.isatty() and sys.stdout.isatty():
            return HUMAN
    except (ValueError, AttributeError):
        pass
    return AGENT


def require_human() -> None:
    who = caller_identity()
    if who != HUMAN:
        raise ApprovalError(
            f"approval refused: caller is '{who}'. Approvals come only from a person at an interactive "
            "terminal; ask the user to run this command themselves."
        )


def _key() -> bytes:
    path = _key_path()
    if path.is_file():
        return path.read_bytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_bytes(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(key)
    return key


_STATUS = re.compile(r"^>?\s*\*\*Status:\*\*[^\n]*$", re.MULTILINE)
_TARGET = re.compile(r"^>[ \t]*\*\*Target version:\*\*[^\n]*\n", re.MULTILINE)
_VOLATILE_SECTIONS = ("Approval", "Evidence")


def approvable_text(text: str) -> str:
    """The part of a spec an approval covers.

    Status, the Approval log and the Evidence log change as work proceeds, and task ticks are
    progress, so they are excluded. So is the target version: moving a story to another release does not
    change what was approved (DEV-343). Goal, criteria, task wording and amendments are covered, so
    any change to what was approved invalidates the record.
    """
    text = _TARGET.sub("", _STATUS.sub("", text))
    for heading in _VOLATILE_SECTIONS:
        text = re.sub(rf"(?ms)^## {heading}\n.*?(?=^## |\Z)", "", text)
    text = re.sub(r"(?m)^- \[[xX]\] ", "- [ ] ", text)
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def content_digest(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    return hashlib.sha256(approvable_text(text).encode("utf-8")).hexdigest()


def _signing_payload(rec: Dict[str, Any]) -> bytes:
    fields = {k: rec[k] for k in ("schema", "story", "phase", "content_sha256", "approver", "approved_at")}
    if "made_by" in rec:  # schema 1 records written before made_by existed verify with the old payload
        fields["made_by"] = rec["made_by"]
    return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sign(rec: Dict[str, Any]) -> str:
    return hmac.new(_key(), _signing_payload(rec), hashlib.sha256).hexdigest()


def record_path(root: Path, story: str, phase: str) -> Path:
    return root / APPROVALS_DIR / f"{story}.{phase}.json"


def create(root: Path, story: str, phase: str, content_file: Path, approver: str,
           made_by: Optional[str] = None) -> Dict[str, Any]:
    """Write a signed, content-bound approval record that also records how it was made."""
    if phase not in PHASES:
        raise ApprovalError(f"unknown phase '{phase}' (expected one of {', '.join(PHASES)})")
    approver = " ".join(str(approver or "").split())
    if not approver:
        raise ApprovalError("an approver name is required")
    if made_by is None:
        made_by = "terminal" if caller_identity() == HUMAN else "agent"
    made_by = str(made_by).strip().lower()
    if made_by not in MADE_BY:
        raise ApprovalError(f"made_by must be one of: {', '.join(MADE_BY)}")
    rec: Dict[str, Any] = {
        "schema": SCHEMA,
        "story": story,
        "phase": phase,
        "content_sha256": content_digest(content_file),
        "approver": approver,
        "approved_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "made_by": made_by,
    }
    rec["signature"] = _sign(rec)
    path = record_path(root, story, phase)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    return rec


@dataclass(frozen=True)
class Verification:
    valid: bool
    reason: str = ""
    record: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {"valid": self.valid, "reason": self.reason,
                "approver": (self.record or {}).get("approver"), "approved_at": (self.record or {}).get("approved_at"),
                "made_by": (self.record or {}).get("made_by")}


def verify(root: Path, story: str, phase: str, content_file: Path) -> Verification:
    """Check that a signed record exists for this story and phase and still matches the content."""
    path = record_path(root, story, phase)
    if not path.is_file():
        return Verification(False, "no_approval")
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rec, dict) or rec.get("schema") != SCHEMA:
            return Verification(False, "bad_record")
        expected = _sign(rec)
    except (OSError, ValueError, KeyError, TypeError):
        return Verification(False, "bad_record")
    if not hmac.compare_digest(str(rec.get("signature", "")), expected):
        return Verification(False, "bad_signature")
    if rec.get("story") != story or rec.get("phase") != phase:
        return Verification(False, "wrong_binding")
    try:
        current = content_digest(content_file)
    except OSError:
        return Verification(False, "content_missing")
    if rec.get("content_sha256") != current:
        return Verification(False, "content_changed", rec)
    return Verification(True, "", rec)


@dataclass(frozen=True)
class SpecSignature:
    """A spec's signature as the lifecycle reads it: ``problem`` stops the work, ``notice`` is only shown."""
    check: Verification
    required: bool
    problem: str = ""
    notice: str = ""


def spec_signature(root: Path, story: str, content_file: Path) -> SpecSignature:
    """Judge a spec's signed approval (DEV-311).

    A signature is optional unless the policy sets ``approvals.require_signature``. A record that was
    forged, damaged or copied from another story always stops the work.
    """
    check = verify(root, story, "spec", content_file)
    required = policy.signature_required(root)
    if check.valid:
        return SpecSignature(check, required)
    if check.reason in TAMPERED:
        return SpecSignature(check, required, f"{story} has a damaged or forged approval record ({check.reason}); "
                             f"a person should check {record_path(root, story, 'spec').relative_to(root).as_posix()}")
    if required:
        return SpecSignature(check, required, f"{story} has no valid signed approval ({check.reason}) and the policy "
                             f"requires one; a person must run 'agtoosa spec approve {story}'")
    return SpecSignature(check, required, "", f"{story} changed after it was approved" if check.reason == "content_changed"
                         else f"{story} has no signed approval; the policy does not require one")


def revoke(root: Path, story: str, phase: str) -> bool:
    path = record_path(root, story, phase)
    if path.is_file():
        path.unlink()
        return True
    return False
