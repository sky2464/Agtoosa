"""Measured context benchmark: graph context packets versus raw file reading (DEV-282).

The harness replays a pinned task set. Each run record carries tokens, tool calls, wall time and
success, either from recorded agent transcripts or from the deterministic offline agent below. The
offline agent is a simulation of a reading policy, not a language model: the report says so, and the
numbers are only as strong as that policy. Token counts use the same four-characters-per-token
estimate on both sides, so the comparison is fair even though the absolute figure is rough.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from agtoosa.core.context_compiler import rerank_by_feedback

WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
DEFAULT_PRICE_PER_MTOK = 3.0
MODES = ("raw", "graph")
RUN_FIELDS = ("task", "mode", "tokens", "tool_calls", "wall_s", "success")
DEFAULT_TASKS = Path("docs/evidence/context-bench/tasks.json")


def estimate_tokens(text: str) -> int:
    return (len(text) + 3) // 4


def load_task_set(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    corpus, tasks = data.get("corpus"), data.get("tasks")
    if not isinstance(corpus, dict) or not isinstance(tasks, list) or not tasks:
        raise ValueError("task set needs a 'corpus' mapping and a non-empty 'tasks' list")
    for task in tasks:
        missing = [k for k in ("id", "target", "query", "needs") if k not in task]
        if missing:
            raise ValueError(f"task {task.get('id', '?')} is missing {missing}")
        unknown = [p for p in task["needs"] if p not in corpus]
        if unknown:
            raise ValueError(f"task {task['id']} needs files outside the corpus: {unknown}")
    return data


def materialize(corpus: Dict[str, str], root: Path) -> None:
    """Write the pinned corpus under root, refusing any path that would leave it."""
    base = root.resolve()
    for rel, text in corpus.items():
        dest = (base / rel).resolve()
        if base not in dest.parents:
            raise ValueError(f"corpus path escapes the workspace: {rel}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")


def _terms(query: str) -> List[str]:
    return sorted({w.lower() for w in WORD.findall(query)})


def _search_hits(corpus: Dict[str, str], query: str) -> List[str]:
    terms = _terms(query)
    return [p for p in sorted(corpus) if any(t in corpus[p].lower() for t in terms)]


def raw_run(task: Dict[str, Any], corpus: Dict[str, str]) -> Dict[str, Any]:
    """Raw policy: one search, then read every file that mentions a query term."""
    start = time.perf_counter()
    read = _search_hits(corpus, task["query"])
    tokens = sum(estimate_tokens(corpus[p]) for p in read)
    return _record(task, "raw", tokens, 1 + len(read), start, read, set(task["needs"]) <= set(read), cited=[])


def graph_run(task: Dict[str, Any], corpus: Dict[str, str], pack: Optional[str], cited: Sequence[str]) -> Dict[str, Any]:
    """Graph policy: take the packet, read the source files it cites, then search only for what is still missing."""
    start = time.perf_counter()
    pack = pack or ""
    cited_files = list(dict.fromkeys(p for p in cited if p in corpus and not p.startswith("tests/")))
    read = list(cited_files)
    calls = 1 + len(read)
    tokens = estimate_tokens(pack) + sum(estimate_tokens(corpus[p]) for p in read)
    if not set(task["needs"]) <= set(read):
        calls += 1
        for p in _search_hits(corpus, task["query"]):
            if p not in read:
                read.append(p)
                calls += 1
                tokens += estimate_tokens(corpus[p])
    return _record(task, "graph", tokens, calls, start, read, set(task["needs"]) <= set(read), cited=cited_files)


def _record(task: Dict[str, Any], mode: str, tokens: int, calls: int, start: float, read: List[str],
            success: bool, cited: List[str]) -> Dict[str, Any]:
    rec = {"task": task["id"], "mode": mode, "tokens": tokens, "tool_calls": calls,
           "wall_s": round(time.perf_counter() - start, 6), "success": bool(success), "files_read": list(read)}
    if mode == "graph":
        rec["read_after_packet"] = [p for p in read if p not in cited and p in task["needs"]]
        rec["edited_outside_packet"] = [p for p in task.get("edits", []) if p not in cited]
    return rec


def validate_runs(runs: Sequence[Dict[str, Any]]) -> List[str]:
    problems: List[str] = []
    for i, run in enumerate(runs):
        miss = [k for k in RUN_FIELDS if k not in run]
        if miss:
            problems.append(f"run {i} is missing {miss}")
        elif run["mode"] not in MODES:
            problems.append(f"run {i} has unknown mode {run['mode']!r}")
    return problems


def summarize(runs: Sequence[Dict[str, Any]], price_per_mtok: float = DEFAULT_PRICE_PER_MTOK) -> Dict[str, Any]:
    out: Dict[str, Any] = {"price_per_mtok_usd": price_per_mtok, "modes": {}}
    for mode in MODES:
        rows = [r for r in runs if r["mode"] == mode]
        tokens = sum(r["tokens"] for r in rows)
        out["modes"][mode] = {
            "runs": len(rows), "tokens": tokens, "tool_calls": sum(r["tool_calls"] for r in rows),
            "wall_s": round(sum(r["wall_s"] for r in rows), 4),
            "success": sum(1 for r in rows if r["success"]),
            "success_rate": round(sum(1 for r in rows if r["success"]) / len(rows), 3) if rows else None,
            "cost_usd": round(tokens * price_per_mtok / 1_000_000, 6),
        }
    raw, graph = out["modes"]["raw"], out["modes"]["graph"]
    out["token_savings_pct"] = round(100 * (raw["tokens"] - graph["tokens"]) / raw["tokens"], 1) if raw["tokens"] else None
    out["tool_call_savings_pct"] = round(100 * (raw["tool_calls"] - graph["tool_calls"]) / raw["tool_calls"], 1) if raw["tool_calls"] else None
    return out


def _task_ids(runs: Sequence[Dict[str, Any]]) -> List[str]:
    return list(dict.fromkeys(r["task"] for r in runs))


def rerank_evaluation(runs: Sequence[Dict[str, Any]], candidates: Dict[str, List[str]],
                      needs: Dict[str, List[str]], k: int = 3) -> Dict[str, Any]:
    """Hit rate of the top-k packet files before and after re-ranking from other tasks' feedback.

    Leave-one-out: a task never sees its own feedback, so the gain is not a replay of the answer.
    """
    graph = {r["task"]: r for r in runs if r["mode"] == "graph"}
    rows, hit_before, hit_after, total = [], 0, 0, 0
    for tid in _task_ids(runs):
        if tid not in graph or tid not in candidates:
            continue
        feedback = [{"read_after": r.get("read_after_packet", []), "edited_outside": r.get("edited_outside_packet", [])}
                    for t, r in graph.items() if t != tid]
        before = candidates[tid][:k]
        after = rerank_by_feedback(candidates[tid], feedback)[:k]
        want = set(needs[tid])
        b, a = len(want & set(before)), len(want & set(after))
        hit_before, hit_after, total = hit_before + b, hit_after + a, total + len(want)
        rows.append({"task": tid, "before": sorted(before), "after": sorted(after), "hits_before": b, "hits_after": a, "needed": len(want)})
    return {"k": k, "method": "leave-one-out", "tasks": rows,
            "hit_rate_before": round(hit_before / total, 3) if total else None,
            "hit_rate_after": round(hit_after / total, 3) if total else None}


def digest(report: Dict[str, Any]) -> str:
    """Hash of the deterministic fields only (wall time varies run to run)."""
    stable = {"agent": report["agent"], "task_set": report["task_set_sha256"],
              "runs": [{k: r[k] for k in ("task", "mode", "tokens", "tool_calls", "success")} for r in report["runs"]],
              "rerank": {k: report["rerank"][k] for k in ("hit_rate_before", "hit_rate_after")}}
    return hashlib.sha256(json.dumps(stable, sort_keys=True).encode()).hexdigest()[:16]


def run_context_benchmark(task_set: Dict[str, Any], compile_pack: Callable[[str], Any],
                          transcripts: Optional[List[Dict[str, Any]]] = None,
                          price_per_mtok: float = DEFAULT_PRICE_PER_MTOK, k: int = 3,
                          raw_text: Optional[bytes] = None) -> Dict[str, Any]:
    """compile_pack(target) returns (pack_text_or_None, ordered cited paths); it is passed in so no store is touched here."""
    corpus, tasks = task_set["corpus"], task_set["tasks"]
    candidates: Dict[str, List[str]] = {}
    packs: Dict[str, Any] = {}
    for task in tasks:
        pack, cited = compile_pack(task["target"])
        packs[task["id"]] = (pack, cited)
        candidates[task["id"]] = list(dict.fromkeys(p for p in cited if not p.startswith("tests/")))
    if transcripts is not None:
        problems = validate_runs(transcripts)
        if problems:
            raise ValueError("; ".join(problems))
        runs, agent = list(transcripts), "recorded transcripts"
    else:
        runs, agent = [], "offline simulation (deterministic reading policy, not a language model)"
        for task in tasks:
            runs.append(raw_run(task, corpus))
            runs.append(graph_run(task, corpus, *packs[task["id"]]))
    needs = {t["id"]: t["needs"] for t in tasks}
    report = {
        "agent": agent,
        "task_set_sha256": hashlib.sha256(raw_text if raw_text is not None else json.dumps(task_set, sort_keys=True).encode()).hexdigest(),
        "tasks": len(tasks), "runs": runs, "summary": summarize(runs, price_per_mtok),
        "rerank": rerank_evaluation(runs, candidates, needs, k),
    }
    report["digest"] = digest(report)
    return report


def render(report: Dict[str, Any]) -> str:
    s = report["summary"]
    lines = [f"Agent: {report['agent']}", f"Task set sha256: {report['task_set_sha256'][:16]}  tasks: {report['tasks']}", "",
             "| Mode | Tokens | Tool calls | Wall s | Success | Cost (USD) |", "|---|---|---|---|---|---|"]
    for mode in MODES:
        m = s["modes"][mode]
        lines.append(f"| {mode} | {m['tokens']} | {m['tool_calls']} | {m['wall_s']} | {m['success']}/{m['runs']} | {m['cost_usd']} |")
    lines += ["", f"Token savings with graph context: {s['token_savings_pct']}%",
              f"Tool-call savings: {s['tool_call_savings_pct']}%",
              f"Cost assumes {s['price_per_mtok_usd']} USD per million input tokens (adjust with --price-per-mtok).", ""]
    r = report["rerank"]
    lines += [f"Packet hit rate at top {r['k']} ({r['method']}): {r['hit_rate_before']} before re-ranking, {r['hit_rate_after']} after.",
              f"Report digest: {report['digest']}"]
    return "\n".join(lines)
