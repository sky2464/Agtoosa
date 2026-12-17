"""Log and CI failure evidence: template mining, frame linking and keyword search (DEV-254). Stdlib only, deterministic."""

import hashlib
import json
import math
import os
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agtoosa.core.security import redact_secrets

STORE = Path(".agtoosa") / "evidence" / "logs.json"
MASKS = [
    (re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b"), "<TS>"),
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<UUID>"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "<IP>"),
    (re.compile(r"\b0x[0-9a-fA-F]+\b|\b[0-9a-fA-F]{12,}\b"), "<HEX>"),
    (re.compile(r"(?<![A-Za-z_])\d+(?:\.\d+)?"), "<N>"),
]
PY_FRAME = re.compile(r'File "([^"]+)", line (\d+), in (\S+)')
PYTEST_FRAME = re.compile(r"^([\w./-]+\.py):(\d+): (?:in (\w+)|\w*Error)", re.M)
JS_FRAME = re.compile(r"at (?:(\S+) )?\(?([\w./\\-]+\.(?:js|ts|jsx|tsx)):(\d+):\d+\)?")
GO_FRAME = re.compile(r"^\s*([\w./-]+\.go):(\d+)", re.M)
FAILED = re.compile(r"^(?:FAILED|FAIL|ERROR)\s+(\S+)", re.M)
MAX_LINES = 200_000


class EvidenceError(ValueError):
    pass


def template(line: str) -> str:
    out = line.strip()
    for pat, repl in MASKS:
        out = pat.sub(repl, out)
    return re.sub(r"\s+", " ", out)


def frames(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for f, ln, fn in PY_FRAME.findall(text):
        out.append({"file": f, "line": int(ln), "func": fn})
    for f, ln, fn in PYTEST_FRAME.findall(text):
        out.append({"file": f, "line": int(ln), "func": fn or ""})
    for fn, f, ln in JS_FRAME.findall(text):
        out.append({"file": f, "line": int(ln), "func": fn})
    for f, ln in GO_FRAME.findall(text):
        out.append({"file": f, "line": int(ln), "func": ""})
    seen, uniq = set(), []
    for fr in out:
        key = (fr["file"], fr["line"], fr["func"])
        if key not in seen:
            seen.add(key)
            uniq.append(fr)
    return uniq


def ingest_text(text: str, kind: str, source: str) -> Dict[str, Any]:
    if kind not in ("log", "ci"):
        raise EvidenceError("kind must be log or ci")
    lines = redact_secrets(text).splitlines()
    if len(lines) > MAX_LINES:
        raise EvidenceError(f"{len(lines)} lines; the limit is {MAX_LINES}")
    tmpl: Dict[str, Dict[str, Any]] = {}
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        t = template(line)
        e = tmpl.setdefault(t, {"template": t, "count": 0, "first_line": n, "last_line": n, "example": line.strip()[:300]})
        e["count"] += 1
        e["last_line"] = n
    failures = []
    if kind == "ci":
        for name in sorted(set(FAILED.findall("\n".join(lines)))):
            failures.append({"name": name[:200]})
    return {"source": source, "kind": kind, "sha": hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16],
            "templates": sorted(tmpl.values(), key=lambda e: (-e["count"], e["template"])), "failures": failures, "frames": frames("\n".join(lines))}


def attach_symbols(frs: List[Dict[str, Any]], finder: Callable[[str, str], Optional[str]]) -> List[Dict[str, Any]]:
    """Attach the graph symbol for each frame. ``finder(file, func)`` returns a node id or None."""
    return [dict(f, symbol=finder(f["file"], f["func"]) if f["func"] else None) for f in frs]


def load(root: Path) -> Dict[str, Any]:
    p = root / STORE
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"runs": {}}
    except ValueError as exc:
        raise EvidenceError(f"{STORE} is damaged") from exc


def save_run(root: Path, run: Dict[str, Any]) -> bool:
    """Store one run; the same content ingested twice is a no-op. Returns whether it was new."""
    data = load(root)
    if run["sha"] in data["runs"]:
        return False
    data["runs"][run["sha"]] = run
    p = root / STORE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return True


def _tokens(s: str) -> List[str]:
    return re.findall(r"[a-z0-9_]{2,}", s.lower())


def search(root: Path, query: str, limit: int = 10) -> List[Dict[str, Any]]:
    """BM25 keyword search over mined templates. Semantic ranking is not part of the core (no embeddings dependency)."""
    docs = [(r["source"], t) for r in load(root)["runs"].values() for t in r["templates"]]
    q = _tokens(query)
    if not docs or not q:
        return []
    toks = [_tokens(t["template"]) for _, t in docs]
    avg = sum(len(t) for t in toks) / len(toks)
    n = len(docs)
    scored = []
    for (src, t), words in zip(docs, toks):
        s = 0.0
        for term in q:
            df = sum(1 for w in toks if term in w)
            if not df:
                continue
            tf = words.count(term)
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            s += idf * (tf * 2.2) / (tf + 1.2 * (0.25 + 0.75 * len(words) / avg)) if tf else 0
        if s > 0:
            scored.append((round(s, 6), src, t))
    scored.sort(key=lambda x: (-x[0], x[1], x[2]["template"]))
    return [{"score": s, "source": src, "template": t["template"], "count": t["count"], "example": t["example"]} for s, src, t in scored[:limit]]
