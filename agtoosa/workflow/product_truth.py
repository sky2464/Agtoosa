"""Claims about the product, each tied to the code it was checked against (DEV-336).

``docs/product-truth.json`` holds the claims. A claim names a file, or a symbol as ``path:Qualified.name``, and the
SHA-256 of that text when a person last read both. When the text changes the claim is stale until someone reads it again
and accepts it. The check cannot tell whether a claim is true, only that its code has not moved since it was accepted.
"""

import datetime
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from agtoosa.core import schema_check
from agtoosa.core.security import is_safe_path

CLAIMS = Path("docs") / "product-truth.json"


class ClaimError(ValueError):
    pass


def read_claims(root: Path) -> Dict[str, Any]:
    path = root / CLAIMS
    if not path.is_file():
        raise ClaimError(f"no {CLAIMS.as_posix()}; see docs/contracts.md for its format")
    try:
        doc = schema_check.read_artifact(path)
        schema_check.require_contract("product-truth", doc)
    except (schema_check.ArtifactError, schema_check.SchemaError) as exc:
        raise ClaimError(f"{CLAIMS.as_posix()}: {exc}") from None
    seen = set()
    for claim in doc["claims"]:
        if claim["id"] in seen:
            raise ClaimError(f"{CLAIMS.as_posix()}: two claims are called {claim['id']}")
        seen.add(claim["id"])
    return doc


def _content(root: Path, rel: str) -> Optional[bytes]:
    """File bytes with one kind of line ending, so a Windows checkout gives the same hash."""
    path = root / rel
    if not is_safe_path(path, root):
        return None
    try:
        return path.read_bytes().replace(b"\r\n", b"\n")
    except OSError:
        return None


def current_hash(root: Path, claim: Dict[str, Any], nodes: Iterable[Dict[str, Any]]) -> Optional[str]:
    """Hash of what the claim points at now; None when it is gone. ``nodes`` come from a current code graph."""
    if claim["kind"] == "file":
        data = _content(root, claim["target"])
        return None if data is None else hashlib.sha256(data).hexdigest()
    path, _, _ = claim["target"].rpartition(":")
    wanted = {f"func:{claim['target']}", f"class:{claim['target']}"}
    node = next((n for n in nodes if n["id"] in wanted and n.get("start_line") and n.get("end_line")), None)
    data = _content(root, path) if node else None
    if node is None or data is None:
        return None
    lines = data.split(b"\n")[node["start_line"] - 1:node["end_line"]]
    return hashlib.sha256(b"\n".join(lines)).hexdigest()


def assess_claims(root: Path, nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows = []
    for claim in read_claims(root)["claims"]:
        now = current_hash(root, claim, nodes)
        state = "gone" if now is None else "fresh" if now == claim["sha256"] else "stale"
        rows.append({"id": claim["id"], "target": claim["target"], "state": state, "text": claim["text"]})
    return {"ok": all(r["state"] == "fresh" for r in rows), "claims": rows}


def accept_claim(root: Path, claim_id: str, nodes: List[Dict[str, Any]]) -> Path:
    """Record the current hash of one claim, after someone read the code and the claim again."""
    doc = read_claims(root)
    claim = next((c for c in doc["claims"] if c["id"] == claim_id), None)
    if claim is None:
        raise ClaimError(f"no claim called {claim_id!r}")
    now = current_hash(root, claim, nodes)
    if now is None:
        raise ClaimError(f"{claim['target']} is gone; change or remove the claim")
    claim.update(sha256=now, checked_at=datetime.date.today().isoformat())
    schema_check.require_contract("product-truth", doc)
    path = root / CLAIMS
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return path
