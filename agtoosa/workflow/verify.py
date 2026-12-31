"""Deterministic verifier gates (DEV-232): a numbered suite with stable exit codes.

1 plan         Master-Plan links point at specs that exist
2 drift        no build-ready or in-progress spec has a forged approval, or lacks a signed one the policy requires
3 evidence     stories at an assurance level that needs evidence are fully proven when done
4 fingerprints evidence files cited by the ledger still match their recorded hashes
5 release      the architecture review is not BLOCKED (needs the graph)

Assurance profile: ``.agtoosa/evidence.yml`` maps a level to the gates it requires. A story's level
is its ``> **Assurance:** <level>`` header, else the ``stories`` override, else ``default``.
"""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import evidence as ev
from agtoosa.core.findings import Finding, RunResult, Unexamined
from agtoosa.security import approvals
from agtoosa.security import policy as pol

GATES = {"plan": 1, "drift": 2, "evidence": 3, "fingerprints": 4, "release": 5}
BY_NUMBER = {str(n): name for name, n in GATES.items()}
RULES = {
    "AGT-VERIFY-PLAN": "Master-Plan references a spec that does not exist",
    "AGT-VERIFY-DRIFT": "Approved spec has no valid signed approval",
    "AGT-VERIFY-EVIDENCE": "Completed story has unproven acceptance criteria",
    "AGT-VERIFY-FINGERPRINT": "Cited evidence file changed or disappeared",
}
DEFAULT_PROFILE: Dict[str, Any] = {
    "version": 1, "default": "basic",
    "levels": {"basic": ["plan", "drift", "fingerprints"],
               "standard": ["plan", "drift", "evidence", "fingerprints"],
               "high": ["plan", "drift", "evidence", "fingerprints", "release"]},
    "stories": {},
}
SPEC_LINK = re.compile(r"\]\((specs/[^)\s]+\.md)\)")
STATUS = re.compile(r"^>?\s*\*\*Status:\*\*\s*([^\n]*)$", re.MULTILINE)
ASSURANCE = re.compile(r"^>?\s*\*\*Assurance:\*\*\s*(\w+)", re.MULTILINE)
STORY_FROM_NAME = re.compile(r"spec-(DEV-\d+[a-z]?)")


def load_profile(root: Path) -> Dict[str, Any]:
    path = root / ".agtoosa" / "evidence.yml"
    if not path.is_file():
        return DEFAULT_PROFILE
    data = pol.parse_yaml(path.read_text(encoding="utf-8"))
    levels = data.get("levels") or DEFAULT_PROFILE["levels"]
    for name, gates in levels.items():
        unknown = [g for g in (gates or []) if g not in GATES]
        if unknown:
            raise pol.PolicyError(f"level '{name}' names unknown gate(s): {', '.join(unknown)}")
    return {"default": data.get("default", "basic"), "levels": levels, "stories": data.get("stories") or {}}


def _specs(root: Path) -> List[Path]:
    return sorted((root / "docs" / "specs").glob("spec-DEV-*.md"))


def _level(profile: Dict[str, Any], story: str, text: str) -> str:
    m = ASSURANCE.search(text)
    return (m.group(1).lower() if m else None) or profile["stories"].get(story) or profile["default"]


def gate_plan(root: Path) -> List[Finding]:
    plan = root / "docs" / "Master-Plan.md"
    if not plan.is_file():
        return [Finding("AGT-VERIFY-PLAN", "error", "docs/Master-Plan.md is missing", "docs/Master-Plan.md")]
    out = []
    text = plan.read_text(encoding="utf-8")
    for n, line in enumerate(text.splitlines(), 1):
        for link in SPEC_LINK.findall(line):
            if not (root / "docs" / link).is_file():
                out.append(Finding("AGT-VERIFY-PLAN", "error", f"Master-Plan links {link} but the file does not exist",
                                   "docs/Master-Plan.md", n))
    return out


def gate_drift(root: Path) -> List[Finding]:
    out = []
    for path in _specs(root):
        text = path.read_text(encoding="utf-8")
        m = STATUS.search(text)
        status = (m.group(1) if m else "").lower()
        story = (STORY_FROM_NAME.search(path.name) or [None, None])[1]
        if story and status.startswith(("build-ready", "in progress")):
            signature = approvals.spec_signature(root, story, path)
            where = path.relative_to(root).as_posix()
            if signature.problem:
                out.append(Finding("AGT-VERIFY-DRIFT", "error", f"{signature.problem} (status '{m.group(1).strip()}')", where))
            elif signature.check.reason == "content_changed":
                out.append(Finding("AGT-VERIFY-DRIFT", "info", signature.notice, where))
    return out


def gate_evidence(root: Path, profile: Dict[str, Any]) -> List[Finding]:
    out = []
    for path in _specs(root):
        text = path.read_text(encoding="utf-8")
        story = (STORY_FROM_NAME.search(path.name) or [None, None])[1]
        m = STATUS.search(text)
        done = bool(m and m.group(1).strip().lstrip("✅✔ ").lower().startswith(("done", "complete", "shipped")))
        needs = "evidence" in (profile["levels"].get(_level(profile, story or "", text)) or [])
        if story and done and needs:
            for reason in ev.guard_completion(root, story):
                out.append(Finding("AGT-VERIFY-EVIDENCE", "error", f"{story}: {reason}", path.relative_to(root).as_posix()))
    return out


def gate_fingerprints(root: Path) -> List[Finding]:
    out = []
    ledgers = sorted((root / ev.EVIDENCE_DIR).glob("DEV-*.jsonl")) if (root / ev.EVIDENCE_DIR).is_dir() else []
    for ledger in ledgers:
        story = ledger.stem
        latest = {e.get("criterion"): e for e in ev._read_ledger(root, story) if e.get("kind") == "run"}
        for entry in latest.values():
            for rel, recorded in (entry.get("files") or {}).items():
                current = ev.file_sha256(root, rel)
                if current != recorded:
                    what = "is missing" if current is None else "changed since it was recorded"
                    out.append(Finding("AGT-VERIFY-FINGERPRINT", "error",
                                       f"{story} {entry.get('criterion')}: cited evidence {rel} {what}", rel))
    return out


def run_gates(root: Path, gates: Optional[List[str]] = None, store: Any = None, strict: bool = False) -> RunResult:
    profile = load_profile(root)
    wanted = gates or sorted(GATES, key=GATES.get)
    result = RunResult("verify", rules=dict(RULES), strict=strict)
    for gate in wanted:
        if gate == "plan":
            result.findings += gate_plan(root)
        elif gate == "drift":
            result.findings += gate_drift(root)
        elif gate == "evidence":
            result.findings += gate_evidence(root, profile)
        elif gate == "fingerprints":
            result.findings += gate_fingerprints(root)
        elif gate == "release":
            if store is None:
                if gates:
                    result.error = "the release gate needs the knowledge graph; run 'agtoosa graph build'"
                else:
                    result.receipt.unexamined.append(Unexamined("gate 5 release (no knowledge graph)", "gate_skipped", True))
                continue
            from agtoosa.core.findings import from_review
            from agtoosa.review.intelligence import ReviewIntelligenceEngine
            sub = from_review(ReviewIntelligenceEngine(store, root).review(), strict=strict)
            result.findings += sub.findings
            result.rules.update(sub.rules)
    result.receipt.requested = len(wanted)
    result.receipt.analyzed = len(wanted) - len(result.receipt.unexamined) - (1 if result.error else 0)
    return result
