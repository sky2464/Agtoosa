#!/usr/bin/env python3
"""Replay past commits to measure context selection (DEV-286).

For each commit the workspace is indexed at the commit's parent, the commit subject is used as the query, and the
score is the share of Python files the commit modified that appear in the pack. Selection never sees the commit itself.

Commits are split by position: every third one is ``dev`` (for tuning), the rest are ``held_out`` (for the decision).
Indexes are cached in ``--cache`` so a second run only measures selection.

    python scripts/replay_context_selection.py --cache /tmp/replay --out docs/evidence/dev-286-replay.json
"""

import argparse
import json
import math
import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Set

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agtoosa.core.topology_compiler import TopologyContextCompiler  # noqa: E402
from agtoosa.graph.query import resolve_node  # noqa: E402
from agtoosa.graph.store import GraphStore  # noqa: E402

BUDGETS = (1500, 6000)
MAX_FILES = 15
PACK_PATH = re.compile(r"^# (\S+?\.py)(?: \(.*)?$", re.MULTILINE)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


def pick_commits(ref: str, count: int) -> List[Dict[str, Any]]:
    """Newest non-merge commits that modified 1 to MAX_FILES existing Python files under agtoosa/."""
    log = git("log", ref, "--no-merges", "--format=@%H%x09%s", "--name-status", "--", "agtoosa")
    commits: List[Dict[str, Any]] = []
    for line in log.splitlines():
        if line.startswith("@"):
            sha, subject = line[1:].split("\t", 1)
            commits.append({"sha": sha, "query": re.sub(r"\s*\(#\d+\)", "", subject), "files": []})
        elif line.startswith("M\t") and line.endswith(".py"):
            commits[-1]["files"].append(line.split("\t", 1)[1])
    chosen = [c for c in commits if 1 <= len(c["files"]) <= MAX_FILES][:count]
    for i, c in enumerate(chosen):
        c["split"] = "dev" if i % 3 == 0 else "held_out"
    return chosen


def index_parent(commit: Dict[str, Any], cache: Path) -> Path:
    work = cache / commit["sha"][:12]
    done = work / ".indexed"
    db = work / ".agtoosa" / "graph.db"
    if done.exists():
        return db
    work.mkdir(parents=True, exist_ok=True)
    archive = subprocess.run(["git", "archive", commit["sha"] + "^"], cwd=ROOT, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(work)], input=archive, check=True)
    subprocess.run([sys.executable, "-m", "agtoosa", "-C", str(work), "graph", "build"], cwd=ROOT,
                   capture_output=True, check=True)
    done.write_text("ok", encoding="utf-8")
    return db


def legacy_pagerank(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, float]:
    """Same scores as the ranking before DEV-286 (20 rounds, dangling mass dropped, repeats counted once)."""
    out: Dict[str, List[str]] = defaultdict(list)
    for e in edges:
        out[e["source_id"]].append(e["target_id"])
    n = len(nodes)
    ranks = {x["id"]: 1.0 / n for x in nodes}
    for _ in range(20):
        fresh = {k: 0.15 / n for k in ranks}
        for src, targets in out.items():
            if src in ranks:
                share = 0.85 * ranks[src] / len(targets)
                for t in set(targets):
                    if t in fresh:
                        fresh[t] += share
        ranks = fresh
    return ranks


def legacy_pack(store: GraphStore, query: str, budget: int, ranks: Dict[str, float]) -> str:
    """Frozen copy of the hand-weighted selection that `agtoosa query` used before DEV-286."""
    render = TopologyContextCompiler(store)._render_skeleton
    candidates: List[Dict[str, Any]] = []
    direct = resolve_node(store, query)
    if direct:
        candidates = [direct, *store.get_neighbors(direct["id"], direction="both")]
    matches = store.query_fts(query, limit=15)
    matched = {m["id"] for m in matches}
    candidates += [m for m in matches if not any(c["id"] == m["id"] for c in candidates)]
    candidates = candidates or store.get_all_nodes()[:15]
    candidates.sort(key=lambda n: ranks.get(n["id"], 0.0) * 100 + (5 if n["id"] in matched else 0)
                    + (2 if n.get("node_type") in ("class", "function") else 0), reverse=True)
    text = f"# 🧭 AgToosa Topology Context Pack for Query: '{query}'\n# Strategy: hybrid | Token Budget: {budget}\n\n"
    used = max(1, math.ceil(len(text) / 4))
    for n in candidates:
        part = render(n)
        cost = max(1, math.ceil(len(part) / 4))
        if used + cost > budget:
            break
        text += part + "\n"
        used += cost
    return text


def pack_files(text: str) -> Set[str]:
    return set(PACK_PATH.findall(text))


def measure(job: Any) -> Dict[str, Any]:
    commit, db, variants = job
    store = GraphStore(Path(db))
    want = set(commit["files"])
    row: Dict[str, Any] = {"commit": commit["sha"][:12], "split": commit["split"], "files": len(want), "hits": {}}
    ranks = legacy_pagerank(store.get_all_nodes(), store.get_all_edges()) if "old" in variants else {}
    for budget in BUDGETS:
        for name in variants:
            if name == "old":
                text = legacy_pack(store, commit["query"], budget, ranks)
            else:
                text = TopologyContextCompiler(store).compile_budgeted_query(commit["query"], budget).content
            row["hits"][f"{name}@{budget}"] = len(want & pack_files(text))
    return row


def summarize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for split in ("dev", "held_out"):
        part = [r for r in rows if r["split"] == split]
        total = sum(r["files"] for r in part)
        result[split] = {"commits": len(part), "changed_files": total, "variants": {}}
        for key in sorted(part[0]["hits"]) if part else []:
            hits = sum(r["hits"][key] for r in part)
            result[split]["variants"][key] = {
                "files_found": hits, "share_of_files": round(hits / total, 4),
                "mean_share_per_commit": round(sum(r["hits"][key] / r["files"] for r in part) / len(part), 4)}
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, required=True, help="directory for exported parents and their indexes")
    ap.add_argument("--ref", default="HEAD", help="newest commit to consider")
    ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--variants", default="old,new", help="comma list of old,new")
    ap.add_argument("--split", choices=["dev", "held_out"], help="measure one split only (use dev while tuning)")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    variants = [v for v in args.variants.split(",") if v in ("old", "new")]
    commits = pick_commits(args.ref, args.count)
    if args.split:
        commits = [c for c in commits if c["split"] == args.split]
    with ThreadPoolExecutor(args.jobs) as pool:
        dbs = list(pool.map(lambda c: str(index_parent(c, args.cache)), commits))
    with ProcessPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(measure, [(c, db, variants) for c, db in zip(commits, dbs)]))
    report = {"ref": git("rev-parse", args.ref).strip(), "budgets": list(BUDGETS), "max_files": MAX_FILES,
              "summary": summarize(rows), "rows": rows}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
