"""Cache-aware session economics from local transcripts (DEV-248).

Reads Claude Code style JSONL transcripts (``usage`` blocks with input, output, cache-creation and cache-read
tokens) and reports where the cost really goes. Local files only: no network, no telemetry.

Costs are *relative weights*, not prices: cache reads 0.1, input 1.0, cache writes 1.25, output 5.0 (per token, input = 1).
They rank turns and sessions against each other; they are not a bill. Override with ``weights``.
"""

import datetime
import json
import re
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

WEIGHTS = {"input": 1.0, "cache_write": 1.25, "cache_read": 0.1, "output": 5.0}
ACK = re.compile(r"^\W*(ok(ay)?|thanks?|thank you|got it|sure|done|yes|no|great|sounds good|noted|understood|will do)\W*$", re.IGNORECASE)
CHATTER_MAX_OUTPUT = 40
DEFAULT_MAX_CONTEXT = 150_000
DEFAULT_IDLE_MINUTES = 60


class EconomicsError(ValueError):
    pass


def _ts(value: Any) -> Optional[datetime.datetime]:
    if not isinstance(value, str):
        return None
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _usage(rec: Dict[str, Any]) -> Optional[Dict[str, int]]:
    for holder in (rec.get("message"), rec):
        u = holder.get("usage") if isinstance(holder, dict) else None
        if isinstance(u, dict):
            g = lambda k: int(u.get(k) or 0)  # noqa: E731
            return {"input": g("input_tokens"), "output": g("output_tokens"), "cache_write": g("cache_creation_input_tokens"),
                    "cache_read": g("cache_read_input_tokens")}
    return None


def _text(rec: Dict[str, Any]) -> str:
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    return ""


def _has_tool_use(rec: Dict[str, Any]) -> bool:
    content = (rec.get("message") or {}).get("content")
    return isinstance(content, list) and any(isinstance(c, dict) and c.get("type") == "tool_use" for c in content)


def read_turns(path: Path) -> Iterator[Dict[str, Any]]:
    """Assistant turns that carry usage. Damaged lines are skipped (and counted by ``load``)."""
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                yield {"damaged": True}
                continue
            if not isinstance(rec, dict):
                continue
            use = _usage(rec)
            if use is None or rec.get("type") not in (None, "assistant"):
                continue
            model = (rec.get("message") or {}).get("model") or rec.get("model")
            yield {"usage": use, "at": _ts(rec.get("timestamp")), "text": _text(rec), "tools": _has_tool_use(rec),
                   "model": model if isinstance(model, str) and model else "unknown"}


def cost(use: Dict[str, int], weights: Optional[Dict[str, float]] = None) -> float:
    w = weights or WEIGHTS
    return sum(use[k] * w[k] for k in WEIGHTS)


def report(path: Path, top: int = 5, weights: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    turns, damaged = [], 0
    for t in read_turns(path):
        if t.get("damaged"):
            damaged += 1
        else:
            turns.append(t)
    if not turns:
        raise EconomicsError(f"{path.name}: no assistant turns with usage found")
    total = {k: sum(t["usage"][k] for t in turns) for k in WEIGHTS}
    cached_total = total["cache_read"] + total["cache_write"] + total["input"]
    rows = []
    for i, t in enumerate(turns, 1):
        u = t["usage"]
        rows.append({"turn": i, "context_tokens": u["input"] + u["cache_read"] + u["cache_write"], "cache_write": u["cache_write"],
                     "cache_read": u["cache_read"], "output": u["output"], "cost": round(cost(u, weights), 1),
                     "chatter": bool(u["output"] <= CHATTER_MAX_OUTPUT and not t["tools"] and ACK.match(t["text"].strip() or "x") is not None)})
    by_model: Dict[str, Dict[str, Any]] = {}
    for t in turns:
        m = by_model.setdefault(t["model"], {"turns": 0, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "cost": 0.0})
        m["turns"] += 1
        for k in WEIGHTS:
            m[k] += t["usage"][k]
        m["cost"] = round(m["cost"] + cost(t["usage"], weights), 1)
    top_turns = sorted(rows, key=lambda r: -r["cost"])[:top]
    spend = {k: round(total[k] * (weights or WEIGHTS)[k], 1) for k in WEIGHTS}
    return {"file": path.name, "turns": len(turns), "damaged_lines": damaged, "tokens": total,
            "cache_read_ratio": round(total["cache_read"] / cached_total, 3) if cached_total else None,
            "cost_by_kind": spend, "by_model": by_model, "cost_total": round(sum(spend.values()), 1),
            "max_context_tokens": max(r["context_tokens"] for r in rows), "top_turns": top_turns,
            "chatter_turns": [r["turn"] for r in rows if r["chatter"]],
            "note": "costs are relative weights (input=1), not prices"}


def resume_check(path: Path, now: Optional[datetime.datetime] = None, max_context: int = DEFAULT_MAX_CONTEXT,
                 idle_minutes: int = DEFAULT_IDLE_MINUTES) -> Dict[str, Any]:
    turns = [t for t in read_turns(path) if not t.get("damaged")]
    if not turns:
        raise EconomicsError(f"{path.name}: no assistant turns with usage found")
    last = turns[-1]
    u = last["usage"]
    context = u["input"] + u["cache_read"] + u["cache_write"]
    stamp = max((t["at"] for t in turns if t["at"]), default=None)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    idle = None
    if stamp is not None:
        stamp = stamp if stamp.tzinfo else stamp.replace(tzinfo=datetime.timezone.utc)
        idle = (now - stamp).total_seconds() / 60
    big, stale = context > max_context, idle is not None and idle > idle_minutes
    warn = big and stale
    return {"warn": warn, "context_tokens": context, "idle_minutes": None if idle is None else round(idle, 1),
            "max_context": max_context, "idle_limit_minutes": idle_minutes, "timestamp_known": stamp is not None,
            "advice": ("The cache has likely expired and the context is large, so resuming rewrites it all at the cache-write rate. "
                       "Start a fresh session with a compiled pack: agtoosa context compile <target> -o pack.md") if warn else ""}


def find_latest(base: Optional[Path] = None) -> Optional[Path]:
    base = base or (Path.home() / ".claude" / "projects")
    files = sorted(base.rglob("*.jsonl"), key=lambda p: p.stat().st_mtime) if base.is_dir() else []
    return files[-1] if files else None
