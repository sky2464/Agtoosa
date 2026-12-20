"""Verified-action contracts for check and repair suggestions (DEV-273 AC-5).

A suggestion is always created as `proposed` with no evidence. It becomes `verified`
only when recorded evidence shows a check that actually ran and exited 0; evidence
is never synthesised here. Static relationships stay labelled as such and are never
presented as causal.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

PROPOSED, VERIFIED, FAILED = "proposed", "verified", "failed"
CAUSAL_PROVENANCE = "interventional"

Runner = Callable[[str], Tuple[int, str]]  # command -> (exit_code, output)


@dataclass
class Evidence:
    command: str
    exit_code: int
    output_digest: str

    def as_dict(self) -> Dict[str, Any]:
        return {"command": self.command, "exit_code": self.exit_code, "output_digest": self.output_digest}


@dataclass
class VerifiedAction:
    kind: str  # check | repair
    target: str
    summary: str
    check_command: str
    evidence: List[Evidence] = field(default_factory=list)
    status: str = PROPOSED

    def as_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "target": self.target, "summary": self.summary,
                "check_command": self.check_command, "status": self.status,
                "evidence": [e.as_dict() for e in self.evidence]}


def propose_action(kind: str, target: str, summary: str, check_command: str) -> VerifiedAction:
    if kind not in ("check", "repair"):
        raise ValueError(f"unknown action kind: {kind}")
    if not check_command.strip():
        raise ValueError("an action needs a check command that can verify it")
    return VerifiedAction(kind, target, summary, check_command)


def verify_action(action: VerifiedAction, runner: Runner) -> VerifiedAction:
    """Run the action's own check through `runner`; only a real exit 0 verifies it."""
    code, output = runner(action.check_command)
    action.evidence.append(Evidence(action.check_command, int(code),
                                    hashlib.sha256((output or "").encode("utf-8")).hexdigest()[:16]))
    action.status = VERIFIED if code == 0 else FAILED
    return action


def attach_external_evidence(action: VerifiedAction, command: str, exit_code: int, output_digest: str) -> VerifiedAction:
    """Accept evidence recorded elsewhere only if it matches the action's check and is well-formed."""
    if command != action.check_command or not isinstance(exit_code, int) or not output_digest:
        action.status = PROPOSED if not action.evidence else action.status
        return action
    action.evidence.append(Evidence(command, exit_code, output_digest))
    action.status = VERIFIED if exit_code == 0 else FAILED
    return action


def label_relationship(edge: Dict[str, Any]) -> Dict[str, Any]:
    """Static graph relationships are associations; only interventional provenance may claim cause."""
    causal = edge.get("provenance") == CAUSAL_PROVENANCE
    return {"source": edge.get("source_id"), "target": edge.get("target_id"), "edge_type": edge.get("edge_type"),
            "label": "causal" if causal else "static_relationship", "causal_claim": causal}
