"""Evidence decision core (DEV-217): four-state evidence, obligations and guarded completion.

Every acceptance criterion in a spec is an *obligation*. Evidence for it lives in an append-only
ledger (``.agtoosa/evidence/<story>.jsonl``). The newest *current* entry decides the state:

* ``proven``       a recorded command exited 0 against the spec as it is now
* ``contradicted`` the newest current entry is a failing run
* ``claimed``      someone asserted it without a run (never enough to complete)
* ``missing``      no entry, or only entries recorded against an older version of the spec

Completion is guarded: a story may only complete when every obligation is ``proven``. Commands run
without a shell and only their exit code and a short redacted tail are kept.
"""

import datetime
from agtoosa.core import criteria as criterion_reader
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core.local_process import command_argv
from agtoosa.core.security import redact_secrets

PROVEN, CONTRADICTED, CLAIMED, MISSING = "proven", "contradicted", "claimed", "missing"
STATES = (PROVEN, CONTRADICTED, CLAIMED, MISSING)
EVIDENCE_DIR = Path(".agtoosa") / "evidence"
STORY_ID = re.compile(r"^DEV-\d+[a-z]?$")
CRITERION = re.compile(r"^\s*-\s*\*\*(AC-\d+)\*\*\s*:\s*(.+)$", re.MULTILINE)
VOLATILE_SECTIONS = ("Approval", "Evidence")
STATUS_LINE = re.compile(r"^>?\s*\*\*Status:\*\*[^\n]*$", re.MULTILINE)


class EvidenceError(ValueError):
    pass


def _spec_path(root: Path, story: str) -> Path:
    if not STORY_ID.match(story or ""):
        raise EvidenceError("expected a story id like DEV-012")
    specs = root / "docs" / "specs"
    found = sorted(specs.glob(f"spec-{story}-*.md")) + sorted(specs.glob(f"spec-{story}.md"))
    if not found:  # shipped specs move to the archive but stay provable
        archived = root / "docs" / "archive" / "specs"
        found = sorted(archived.glob(f"spec-{story}-*.md")) + sorted(archived.glob(f"spec-{story}.md"))
    if not found:
        raise EvidenceError(f"no spec found for {story} in docs/specs")
    return found[0]


def spec_fingerprint(text: str) -> str:
    """Hash of what the evidence is about: criteria and tasks wording, not status or logs."""
    text = STATUS_LINE.sub("", text)
    for heading in VOLATILE_SECTIONS:
        text = re.sub(rf"(?ms)^## {heading}\n.*?(?=^## |\Z)", "", text)
    text = re.sub(r"(?m)^- \[[xX]\] ", "- [ ] ", text)
    return hashlib.sha256("\n".join(l.rstrip() for l in text.strip().splitlines()).encode("utf-8")).hexdigest()[:16]


def open_task(line: str) -> str:
    """A spec line as the fingerprint sees it: a ticked task reads like an open one."""
    return re.sub(r"^- \[[xX]\] ", "- [ ] ", line.rstrip())


def obligations(root: Path, story: str) -> List[Dict[str, str]]:
    text = _spec_path(root, story).read_text(encoding="utf-8")
    return [{"id": key, "text": body} for key, body in criterion_reader.pairs(text)]


def ledger_path(root: Path, story: str) -> Path:
    return root / EVIDENCE_DIR / f"{story}.jsonl"


def _read_ledger(root: Path, story: str) -> List[Dict[str, Any]]:
    path = ledger_path(root, story)
    if not path.is_file():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue  # a damaged line is ignored, never trusted
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def _append(root: Path, story: str, entry: Dict[str, Any]) -> None:
    path = ledger_path(root, story)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _check_criterion(root: Path, story: str, criterion: str) -> str:
    if criterion not in {o["id"] for o in obligations(root, story)}:
        raise EvidenceError(f"{story} has no criterion {criterion}")
    return _spec_path(root, story).read_text(encoding="utf-8")


def claim(root: Path, story: str, criterion: str, note: str) -> Dict[str, Any]:
    """Record an assertion with no run behind it. It can never reach ``proven``."""
    text = _check_criterion(root, story, criterion)
    entry = {"criterion": criterion, "kind": "claim", "note": " ".join(redact_secrets(note).split())[:300],
             "spec": spec_fingerprint(text), "at": _now()}
    _append(root, story, entry)
    return entry


def file_sha256(root: Path, rel: str) -> Optional[str]:
    try:
        return hashlib.sha256((root / rel).read_bytes()).hexdigest()
    except OSError:
        return None


def run(root: Path, story: str, criterion: str, command: str, timeout: int = 900,
        cite: Optional[List[str]] = None) -> Dict[str, Any]:
    """Run a command (no shell) and record its exit code against the criterion.

    ``cite`` names evidence files (test output, reports) whose content hash is recorded, so the
    ``fingerprints`` verify gate can detect later tampering.
    """
    text = _check_criterion(root, story, criterion)
    argv = command_argv(command)
    if not argv:
        raise EvidenceError("a command is required")
    try:
        res = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        code, tail = res.returncode, "\n".join((res.stdout + res.stderr).strip().splitlines()[-5:])
    except (OSError, subprocess.TimeoutExpired) as exc:
        code, tail = 127, type(exc).__name__
    files = {}
    for rel in cite or []:
        digest = file_sha256(root, rel)
        if digest is None:
            raise EvidenceError(f"cited evidence file not found: {rel}")
        files[rel] = digest
    entry = {"criterion": criterion, "kind": "run", "files": files, "command": redact_secrets(" ".join(argv)), "exit_code": code,
             "tail": redact_secrets(tail)[:400], "spec": spec_fingerprint(text), "at": _now()}
    _append(root, story, entry)
    return entry


def record_passed(root: Path, story: str, criterion: str, command: str, tail: str = "") -> Dict[str, Any]:
    """Record a test run that already passed against a criterion, without running it again (DEV-422)."""
    text = _check_criterion(root, story, criterion)
    entry = {"criterion": criterion, "kind": "run", "files": {}, "command": redact_secrets(command), "exit_code": 0,
             "tail": redact_secrets(tail)[:400], "spec": spec_fingerprint(text), "at": _now(), "source": "build"}
    _append(root, story, entry)
    return entry


def status(root: Path, story: str) -> Dict[str, Any]:
    """State of every obligation, with the reason it is in that state."""
    text = _spec_path(root, story).read_text(encoding="utf-8")
    current = spec_fingerprint(text)
    entries = _read_ledger(root, story)
    alias = root / ".agtoosa/criterion-aliases" / f"{story}.json"
    if alias.is_file() and alias.resolve().is_relative_to(root.resolve()):
        mapping = json.loads(alias.read_text(encoding="utf-8"))
        if mapping["story"] == story and mapping["after"] == current:
            inverse = {v: k for k, v in mapping["ids"].items()}
            lines = mapping.get("lines", {})  # absent in maps written by 0.1.1
            original = "\n".join(lines.get(open_task(line)) or criterion_reader.REFERENCE.sub(
                lambda m: inverse.get(m[0], m[0]), line) for line in text.splitlines())
            if spec_fingerprint(original) == mapping["before"]:
                for entry in entries:
                    if entry.get("spec") == mapping["before"]:
                        entry["criterion"] = mapping["ids"].get(entry["criterion"], entry["criterion"])
                        entry["spec"] = current
    rows = []
    for ob in obligations(root, story):
        mine = [e for e in entries if e.get("criterion") == ob["id"]]
        fresh = [e for e in mine if e.get("spec") == current]
        if fresh:
            last = fresh[-1]
            if last.get("kind") == "run":
                state = PROVEN if last.get("exit_code") == 0 else CONTRADICTED
                why = f"`{last.get('command')}` exit {last.get('exit_code')} at {last.get('at')}"
            else:
                state, why = CLAIMED, f"asserted without a run: {last.get('note')}"
        elif mine:
            state, why = MISSING, "evidence was recorded against an older version of the spec; run it again"
        else:
            state, why = MISSING, "no evidence recorded"
        rows.append({"criterion": ob["id"], "text": ob["text"], "state": state, "reason": why})
    counts = {s: sum(1 for r in rows if r["state"] == s) for s in STATES}
    return {"story": story, "obligations": rows, "counts": counts,
            "complete": bool(rows) and counts[PROVEN] == len(rows)}


def guard_completion(root: Path, story: str) -> List[str]:
    """Reasons completion is refused; empty means every obligation is proven."""
    try:
        report = status(root, story)
    except EvidenceError as exc:
        return [str(exc)]
    if not report["obligations"]:
        return [f"{story} has no acceptance criteria to prove"]
    return [f"{r['criterion']} is {r['state']}: {r['reason']}" for r in report["obligations"] if r["state"] != PROVEN]
