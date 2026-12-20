#!/usr/bin/env python3
"""Paired run against the pinned reference tool (DEV-275, paired-comparison-protocol.md).

Run once per Agtoosa install profile, with that profile's interpreter:

  python docs/evidence/reference_adapter.py --profile core \
      --reference-bin <venv>/bin/<reference cli> --agtoosa-bin <venv>/bin/agtoosa

It indexes throwaway copies of both corpora with no provider keys in the environment, converts the
reference tool's graph.json to the gold id format, scores both sides with the scoring functions of
scripts/evaluate_graph_quality.py, times both command lines, and records the results in paired-runs.json
and raw/.

Conversion rules. They lean towards giving the reference tool credit:
- `contains`, `method` and `defines` are all `contains`; `calls` and `inherits` keep their names.
- A node is a function if its label ends in "()" or it is the target of `method` or `defines`,
  otherwise a class. Its owner comes from the `method` or `defines` edge.
- A function nested in a function has no edge in the reference graph. The nesting is read back from
  the node id ("..._audited_wrapper" is audited.wrapper). No `contains` edge is invented for it.
- SQL quotes and the default `public.` schema are removed from names, "A::A" is read as A.A, and an
  inheritance target is written as "type:Base", which is how the gold labels spell it.
- File, namespace, rationale, external and synthetic "script" nodes are not symbols and are dropped.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from evaluate_graph_quality import run_evaluation, score, score_family  # noqa: E402

CORPORA = {"held_out": "heldout_graph", "development": "trusted_graph"}
PLACEHOLDERS = ("func_call:", "type:", "import:")


def convert_reference(graph: dict) -> tuple[set[str], set[tuple]]:
    """Reference graph.json -> (symbol node ids, typed edges) in gold id format."""
    by_id = {n["id"]: n for n in graph["nodes"]}
    links = graph.get("links") or graph.get("edges") or []
    owner = {e["target"]: e["source"] for e in links if e["relation"] in ("method", "defines")}

    def is_file(n: dict) -> bool:
        return bool(n.get("source_file")) and n.get("label") == Path(n["source_file"]).name

    def bare(n: dict) -> str:
        name = n["label"].removesuffix("()").lstrip(".").replace("::", ".")
        return name.replace('"', "").removeprefix("public.")

    out: dict[str, str] = {}
    callables: dict[tuple[str, str], str] = {}
    pending = []
    for nid, n in by_id.items():
        path = n.get("source_file")
        if not path or n.get("file_type") != "code" or n.get("type") == "namespace":
            continue
        if is_file(n):
            out[nid] = f"file:{path}"
        elif not n["label"].endswith(" script"):
            pending.append((len(nid), nid, n, path))
    for _, nid, n, path in sorted(pending, key=lambda item: item[:2]):
        parent = by_id.get(owner.get(nid, ""))
        if parent is not None and is_file(parent):
            parent = None
        is_func = n["label"].endswith("()") or nid in owner
        name = bare(n)
        if parent is not None:
            name = f"{bare(parent)}.{name}"
        elif is_func:
            for (p, outer_id), outer_name in callables.items():
                if p == path and nid == f"{outer_id}_{name}":
                    name = f"{outer_name}.{name}"
                    break
        if is_func:
            callables[(path, nid)] = name
        out[nid] = f"{'func' if is_func else 'class'}:{path}:{name}"

    edges = set()
    for e in links:
        kind = "contains" if e["relation"] in ("contains", "method", "defines") else e["relation"]
        if e["source"] in out and e["target"] in out:
            target = out[e["target"]]
            if kind == "inherits":  # gold names a base class by type, not by node
                target = f"type:{target.rsplit(':', 1)[-1]}"
            edges.add((out[e["source"]], kind, target))
    nodes = {v for v in out.values() if not v.startswith("file:")}
    return nodes, edges


def _summary(family: dict) -> dict:
    return {
        **{m: family[m] for m in ("node_precision", "node_recall", "edge_precision", "edge_recall")},
        "nodes": {k: family["nodes"][k] for k in ("tp", "fp", "fn")},
        "edges": {k: family["edges"][k] for k in ("tp", "fp", "fn")},
    }


def _internal_edges(manifest: dict, predicted: dict[str, set]) -> dict:
    """Secondary view: edges whose target is a symbol, not an unresolved-name placeholder."""
    out = {}
    for name, fam in manifest["families"].items():
        gold = {tuple(e) for e in fam["edges"] if not e[2].startswith(PLACEHOLDERS)}
        got = {e for e in predicted[name] if e[1] in fam["edge_types"] and not e[2].startswith(PLACEHOLDERS)}
        s = score(got, gold, set())
        out[name] = {k: s[k] for k in ("precision", "recall", "tp", "fp", "fn")}
    return out


def _run(cmd: list[str], cwd: Path, home: Path) -> tuple[str, str]:
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home)}
    done = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=300)
    if done.returncode != 0:
        raise RuntimeError(f"{cmd} failed: {done.stderr[-800:]}")
    return done.stdout, done.stderr


def _timed_cli(cmd: list[str], cwd: Path, home: Path) -> dict:
    """Wall time and peak resident memory of one command line (macOS /usr/bin/time -l)."""
    start = time.perf_counter()
    stdout, stderr = _run(["/usr/bin/time", "-l", *cmd], cwd, home)
    ms = (time.perf_counter() - start) * 1000
    rss = next(int(l.split()[0]) for l in stderr.splitlines() if "maximum resident set size" in l)
    return {"ms": round(ms, 3), "max_rss_bytes": rss, "stdout_chars": len(stdout)}


def time_tool(corpus: Path, work: Path, home: Path, index: list[str], query: list[str], repeats: int) -> dict:
    phases: dict[str, list] = {"cold_index": [], "warm_index": [], "update_index": [], "query": []}
    for i in range(repeats):
        copy = work / f"t{i}"
        shutil.copytree(corpus, copy, ignore=shutil.ignore_patterns("gold.json", "*.lock"))
        phases["cold_index"].append(_timed_cli(index, copy, home))
        phases["warm_index"].append(_timed_cli(index, copy, home))
        source = copy / "python" / "inventory.py"
        source.write_text(source.read_text() + "\n\ndef added_by_timing():\n    return 1\n")
        phases["update_index"].append(_timed_cli(index, copy, home))
        phases["query"].append(_timed_cli(query, copy, home))
    out = {}
    for name, samples in phases.items():
        out[name] = {"samples": samples, "median_ms": round(statistics.median(s["ms"] for s in samples), 3),
                     "max_rss_bytes": max(s["max_rss_bytes"] for s in samples)}
    chars = phases["query"][0]["stdout_chars"]
    out["query_output_tokens_estimate"] = chars // 4
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--profile", required=True, choices=("core", "grammars"))
    p.add_argument("--reference-bin", required=True)
    p.add_argument("--agtoosa-bin", required=True)
    p.add_argument("--repeats", type=int, default=5)
    a = p.parse_args()
    cohort = json.loads((HERE / "cohort-freeze.json").read_text(encoding="utf-8"))
    head = cohort["commits"]["agtoosa"]
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    work = Path(tempfile.mkdtemp())
    home = work / "home"
    home.mkdir()
    raw: dict = {"profile": a.profile, "commits": cohort["commits"], "quality": {}}
    runs_path = HERE / "paired-runs.json"
    records = json.loads(runs_path.read_text(encoding="utf-8"))
    hw = cohort["hardware"]

    for split, folder in CORPORA.items():
        fixtures = ROOT / "tests" / "fixtures" / folder
        manifest = json.loads((fixtures / "gold.json").read_text(encoding="utf-8"))
        copy = work / f"ref-{split}"
        shutil.copytree(fixtures, copy, ignore=shutil.ignore_patterns("gold.json", "*.lock"))
        _run([a.reference_bin, "update", "."], copy, home)
        graph = json.loads(next(copy.glob("*-out/graph.json")).read_text(encoding="utf-8"))
        nodes, edges = convert_reference(graph)

        ref_family, ref_edges, agt_family = {}, {}, {}
        ours = run_evaluation(fixtures)
        for name, fam in manifest["families"].items():
            prefix = fam["root"].rstrip("/") + "/"
            fam_nodes = {n for n in nodes if n.split(":", 2)[1].startswith(prefix)}
            fam_edges = {e for e in edges if e[0].split(":", 2)[1].startswith(prefix)}
            ref_family[name] = _summary(score_family(fam, fam_nodes, fam_edges))
            ref_edges[name] = fam_edges
            agt_family[name] = _summary(ours["families"][name])

        raw["quality"][split] = {"agtoosa": agt_family, "reference": ref_family,
                                 "reference_internal_edges": _internal_edges(manifest, ref_edges),
                                 "reference_graph": graph}
        run_id = f"DEV-275-{split}-{a.profile}"
        records["runs"] = [r for r in records["runs"] if r.get("run_id") != run_id]
        records["runs"].append({
            "run_id": run_id, "date": now, "competitor": "reference tool",
            "competitor_version": cohort["commits"]["reference"], "agtoosa_version": head,
            "corpus": f"tests/fixtures/{folder}", "corpus_split": split,
            "metric": "node and edge precision/recall per family",
            "scope": f"static code extraction only, Agtoosa '{a.profile}' install profile, offline; "
                     "no retrieval, answer or citation evaluation",
            "agtoosa_result": agt_family, "competitor_result": ref_family,
            "command": f"python docs/evidence/reference_adapter.py --profile {a.profile} "
                       "--reference-bin <reference venv> --agtoosa-bin <agtoosa venv>",
            "environment": f"{hw['system']} {hw['machine']}, Python {hw['python']}, {hw['cpu_count']} CPUs, "
                           f"{hw['memory_bytes'] // 2**30} GiB",
        })

    held = ROOT / "tests" / "fixtures" / CORPORA["held_out"]
    (work / "a").mkdir()
    (work / "r").mkdir()
    raw["latency"] = {
        "corpus": "held_out", "repeats": a.repeats, "model_tokens": 0, "cost_usd": 0,
        "agtoosa": time_tool(held, work / "a", home, [a.agtoosa_bin, "graph", "build"],
                             [a.agtoosa_bin, "graph", "query", "normalize"], a.repeats),
        "reference": time_tool(held, work / "r", home, [a.reference_bin, "update", "."],
                               [a.reference_bin, "query", "normalize"], a.repeats),
    }
    runs_path.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    (HERE / "raw").mkdir(exist_ok=True)
    (HERE / "raw" / f"paired-{a.profile}-{head[:8]}.json").write_text(json.dumps(raw, indent=2) + "\n",
                                                                      encoding="utf-8")
    shutil.rmtree(work)
    return 0


if __name__ == "__main__":
    sys.exit(main())
