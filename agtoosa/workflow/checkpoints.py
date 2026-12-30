"""Human verification checkpoints at the end of a build phase (DEV-261).

A spec groups tasks under ``### Phase N: name`` and may add ``- **Checkpoint**: what to try | expect: result``.
A person confirms a checkpoint; the record names the verifier and the commit, and any later change to the phase invalidates it.
"""

import datetime
import getpass
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.security import approvals
from agtoosa.workflow import spec_authoring as sa

DIR = Path(".agtoosa") / "checkpoints"
PHASE = re.compile(r"^### Phase (\d+)[:.]?\s*(.*)$", re.M)
CHECKPOINT = re.compile(r"^- \*\*Checkpoint\*\*:\s*(.+)$", re.M)
BOX = re.compile(r"^- \[[ xX]\]", re.M)


class CheckpointError(ValueError):
    pass


def phases(root: Path, story: str) -> List[Dict[str, Any]]:
    text = sa.find_spec(root, story).read_text(encoding="utf-8")
    marks = list(PHASE.finditer(text))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        nxt_h2 = re.search(r"^## ", text[m.end():end], re.M)
        if nxt_h2:
            end = m.end() + nxt_h2.start()
        body = text[m.start():end]
        cp = CHECKPOINT.search(body)
        steps, _, expect = (cp.group(1).partition("| expect:") if cp else ("", "", ""))
        out.append({"phase": m.group(1), "name": m.group(2).strip(), "has_checkpoint": cp is not None, "steps": steps.strip(), "expect": expect.strip(),
                    "hash": hashlib.sha256(BOX.sub("- [ ]", body).encode()).hexdigest()[:16]})
    return out


def _path(root: Path, story: str) -> Path:
    return root / DIR / f"{story}.json"


def records(root: Path, story: str) -> Dict[str, Any]:
    p = _path(root, story)
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError as exc:
        raise CheckpointError(f"{p.name} is damaged") from exc


def status(root: Path, story: str) -> List[Dict[str, Any]]:
    rec = records(root, story)
    out = []
    for ph in phases(root, story):
        if not ph["has_checkpoint"]:
            continue
        r = rec.get(ph["phase"])
        state = "unconfirmed" if r is None else ("confirmed" if r["phase_hash"] == ph["hash"] else "invalidated")
        out.append(dict(ph, state=state, record=r))
    return out


def blockers(root: Path, story: str) -> List[str]:
    try:
        return [f"phase {p['phase']} checkpoint is {p['state']}: {p['steps'][:80]}" for p in status(root, story) if p["state"] != "confirmed"]
    except sa.SpecError:
        return []


def _head(root: Path) -> str:
    p = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout.strip() if p.returncode == 0 else "no-git"


def confirm(root: Path, story: str, phase: str, verifier: Optional[str] = None, today: Optional[datetime.date] = None) -> Dict[str, Any]:
    approvals.require_human()
    cur = next((p for p in status(root, story) if p["phase"] == phase), None)
    if cur is None:
        raise CheckpointError(f"phase {phase} has no checkpoint")
    rec = records(root, story)
    rec[phase] = {"verifier": verifier or getpass.getuser(), "commit": _head(root), "phase_hash": cur["hash"], "on": (today or datetime.date.today()).isoformat()}
    p = _path(root, story)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return rec[phase]
