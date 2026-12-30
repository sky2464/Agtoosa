"""Context explain, coverage diagnostics and the pack-versus-plain-search rubric (DEV-255)."""

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import citations as cit
from agtoosa.core import schema_check
from agtoosa.core.context_compiler import DEFAULT_PACK_BUDGET, ContextCompiler
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.scanner import (
    DEFAULT_IGNORE_DIRS_LOWER, DEFAULT_IGNORE_EXTENSIONS, DEFAULT_IGNORE_FILENAMES, MAX_FILE_BYTES,
)

SAMPLE = 5


def tokens(text: str) -> int:
    """Rough, tokenizer-free estimate (4 characters per token), applied the same way to both sides."""
    return (len(text) + 3) // 4


def coverage(store: GraphStore, root: Path) -> Dict[str, Any]:
    """What the graph could not see: unresolved imports, unsupported languages, oversized files."""
    edges = store.get_all_edges()
    linked = {e["source_id"] for e in edges if e["edge_type"] == "references" and e.get("provenance") in ("resolved", "ambiguous")}
    # Imports with no in-repo target (stdlib and third-party imports land here too) and unresolved calls.
    unlinked = [n for n in store.get_nodes_by_type("import") if n["id"] not in linked]
    unresolved_calls = [e for e in edges if e.get("provenance") == "unresolved"]
    parsers = ParserEngine().parsers
    unsupported: Dict[str, int] = {}
    for rel in store.get_fingerprints():
        p = Path(rel)
        if not any(parser.can_parse(p) for parser in parsers):
            unsupported[p.suffix.lower() or p.name] = unsupported.get(p.suffix.lower() or p.name, 0) + 1
    oversized: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d.lower() not in DEFAULT_IGNORE_DIRS_LOWER]
        for name in filenames:
            path = Path(dirpath) / name
            if path.suffix.lower() in DEFAULT_IGNORE_EXTENSIONS or name.lower() in DEFAULT_IGNORE_FILENAMES:
                continue
            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    oversized.append(path.relative_to(root).as_posix())
            except OSError:
                continue
    return {
        "unresolved_imports": {"count": len(unlinked), "note": "no in-repo target; includes stdlib and third-party",
                               "sample": [f"{n['name']} ({n['path']})" for n in unlinked[:SAMPLE]]},
        "unresolved_calls": {"count": len(unresolved_calls),
                             "sample": [f"{e['source_id']} -> {e['target_id']}" for e in unresolved_calls[:SAMPLE]]},
        "unsupported_files": {"count": sum(unsupported.values()), "by_extension": dict(sorted(unsupported.items()))},
        "files_over_limit": {"limit_bytes": MAX_FILE_BYTES, "count": len(oversized), "sample": sorted(oversized)[:SAMPLE]},
    }


def explain(store: GraphStore, root: Path, target: str, hybrid: bool = False, radius: int = 2,
            budget_tokens: int = DEFAULT_PACK_BUDGET) -> Optional[Dict[str, Any]]:
    compiler = ContextCompiler(store, root)
    pack = compiler.compile_context(target, radius=radius, hybrid=hybrid, budget_tokens=budget_tokens)
    if pack is None:
        return None
    seen, items = set(), []
    for item in compiler.last_items:
        key = (item["id"], item["citation"]["reason"])
        if key not in seen:
            seen.add(key)
            items.append(item)
    stale = [i for i in items if i["citation"]["freshness"] != cit.FRESH]
    report = {
        "target": target,
        "pack_tokens": tokens(pack),
        "included": items,
        "excluded": compiler.last_excluded,
        "stale": stale,
        "coverage": coverage(store, root),
    }
    schema_check.require_contract("context-compilation", report)
    return report


def render_explain(report: Dict[str, Any]) -> str:
    out = [f"# Context explain: {report['target']}", f"Pack size: ~{report['pack_tokens']} tokens", "", "## Included"]
    for i in report["included"]:
        c = i["citation"]
        flag = "" if c["freshness"] == cit.FRESH else f"  ⚠️ {c['freshness']}"
        loc = c["path"] + (f":L{c['start_line']}" if c["start_line"] else "")
        out.append(f"- {i['node_type']} {i['name']} — {loc} @{c['revision'] or 'none'}{flag}\n    why: {c['reason']}")
    out += ["", "## Excluded"] + ([f"- {e['name']} ({e['path']}): {e['reason']}" for e in report["excluded"]] or ["- nothing was cut"])
    out += ["", "## Stale"]
    out += [f"- {i['citation']['path']}: {i['citation']['freshness']} since the last graph build; run `agtoosa graph build`"
            for i in report["stale"]] or ["- none; every cited file matches its indexed revision"]
    cov = report["coverage"]
    out += ["", "## Coverage",
            f"- imports with no in-repo target (includes stdlib/third-party): {cov['unresolved_imports']['count']}",
            f"- unresolved calls: {cov['unresolved_calls']['count']}",
            f"- unsupported files: {cov['unsupported_files']['count']} {cov['unsupported_files']['by_extension'] or ''}".rstrip(),
            f"- files over {cov['files_over_limit']['limit_bytes'] // 1024 // 1024} MB (not indexed): {cov['files_over_limit']['count']}"]
    return "\n".join(out)


# --- rubric: pack versus plain search ------------------------------------------------------------

WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")


def plain_search_baseline(store: GraphStore, root: Path, query: str) -> Dict[str, Any]:
    """What an agent pays without a pack: read every indexed file that mentions any query term."""
    terms = {w.lower() for w in WORD.findall(query)}
    files, total = [], 0
    for rel in sorted(store.get_fingerprints()):
        try:
            text = (root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if any(t in text.lower() for t in terms):
            files.append(rel)
            total += tokens(text)
    return {"files": files, "tokens": total}


def run_rubric(store: GraphStore, root: Path, rubric: List[Dict[str, Any]], hybrid: bool = False) -> Dict[str, Any]:
    rows = []
    for task in rubric:
        compiler = ContextCompiler(store, root)
        pack = compiler.compile_context(task["target"], hybrid=hybrid)
        base = plain_search_baseline(store, root, task.get("query") or task["target"])
        cited = {i["citation"]["path"] for i in compiler.last_items}
        expect = set(task.get("expect") or [])
        rows.append({
            "target": task["target"],
            "pack_tokens": tokens(pack or ""),
            "baseline_tokens": base["tokens"],
            "ratio": round(tokens(pack or "") / base["tokens"], 3) if base["tokens"] else None,
            "pack_recall": round(len(expect & cited) / len(expect), 2) if expect else None,
            "baseline_recall": round(len(expect & set(base["files"])) / len(expect), 2) if expect else None,
            "resolved": pack is not None,
        })
    ok = [r for r in rows if r["ratio"] is not None]
    return {"tasks": rows,
            "total_pack_tokens": sum(r["pack_tokens"] for r in rows),
            "total_baseline_tokens": sum(r["baseline_tokens"] for r in rows),
            "mean_ratio": round(sum(r["ratio"] for r in ok) / len(ok), 3) if ok else None}


def render_rubric(report: Dict[str, Any]) -> str:
    out = ["| Task | Pack tokens | Plain-search tokens | Ratio | Pack recall | Search recall |", "|---|---|---|---|---|---|"]
    for r in report["tasks"]:
        out.append(f"| {r['target']} | {r['pack_tokens']} | {r['baseline_tokens']} | {r['ratio']} | {r['pack_recall']} | {r['baseline_recall']} |")
    out.append(f"\nTotal: pack {report['total_pack_tokens']} tokens vs plain search {report['total_baseline_tokens']} (mean ratio {report['mean_ratio']})")
    return "\n".join(out)


def load_rubric(path: Path) -> List[Dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    tasks = data.get("tasks") if isinstance(data, dict) else data
    if not isinstance(tasks, list) or not all(isinstance(t, dict) and "target" in t for t in tasks):
        raise ValueError("rubric must be a list of {target, query?, expect?} objects")
    return tasks
