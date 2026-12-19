#!/usr/bin/env python3
"""Measured graph-quality evaluation (DEV-046, reworked by DEV-064).

Precision and recall are computed from real true-positive / false-positive /
false-negative counts against a hand-labelled gold manifest
(`tests/fixtures/trusted_graph/gold.json`), per language family, for symbol nodes
and for directed typed edges. Raw counts and the declared denominators are
reported. The corpus is a small smoke suite: three families only.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from agtoosa.core.model import ResolutionStatus
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.resolver import resolve_node_candidates

METRICS = ("node_precision", "node_recall", "edge_precision", "edge_recall")
SCORED_NODE_TYPES = ("class", "function", "table")


def validate_manifest(manifest: dict[str, Any]) -> list[str]:
    """Return problems that make a gold manifest unusable (empty or incomplete)."""
    problems: list[str] = []
    families = manifest.get("families")
    if not isinstance(families, dict) or not families:
        return ["manifest has no families"]
    for name, fam in families.items():
        if not isinstance(fam, dict):
            problems.append(f"{name}: family is not an object")
            continue
        for key in ("root", "edge_types", "nodes", "edges"):
            if not fam.get(key):
                problems.append(f"{name}: missing or empty '{key}'")
        if name not in (manifest.get("floors") or {}):
            problems.append(f"{name}: no declared floors")
    return problems


def _ratio(num: int, den: int) -> float | None:
    return None if den == 0 else round(num / den, 4)


def score(predicted: set, gold: set, negatives: set) -> dict[str, Any]:
    """TP/FP/FN counts. A predicted item that is not gold is a false positive."""
    tp = predicted & gold
    fp = predicted - gold
    fn = gold - predicted
    return {
        "tp": len(tp), "fp": len(fp), "fn": len(fn),
        "precision": _ratio(len(tp), len(tp) + len(fp)),
        "recall": _ratio(len(tp), len(tp) + len(fn)),
        "gold_total": len(gold),
        "predicted_total": len(predicted),
        "false_positives": sorted(map(str, fp)),
        "missed": sorted(map(str, fn)),
        "known_negatives_hit": sorted(map(str, predicted & negatives)),
    }


def score_family(fam: dict[str, Any], pred_nodes: set[str], pred_edges: set[tuple]) -> dict[str, Any]:
    edge_types = set(fam["edge_types"])
    gold_nodes = set(fam["nodes"])
    neg_nodes = set(fam.get("negative_nodes", []))
    gold_edges = {tuple(e) for e in fam["edges"]}
    neg_edges = {tuple(e) for e in fam.get("negative_edges", [])}
    scoped_edges = {e for e in pred_edges if e[1] in edge_types}
    nodes = score(pred_nodes, gold_nodes, neg_nodes)
    edges = score(scoped_edges, gold_edges, neg_edges)
    return {
        "nodes": nodes, "edges": edges,
        "node_precision": nodes["precision"], "node_recall": nodes["recall"],
        "edge_precision": edges["precision"], "edge_recall": edges["recall"],
    }


def check_floors(results: dict[str, Any], floors: dict[str, Any]) -> list[str]:
    """A metric below its declared floor is a regression; an unmeasurable one fails."""
    bad: list[str] = []
    for fam, want in floors.items():
        got = results.get(fam)
        if got is None:
            bad.append(f"{fam}: family not evaluated")
            continue
        for metric in METRICS:
            value = got[metric]
            if value is None or value < want.get(metric, 0.0):
                bad.append(f"{fam}.{metric}={value} below floor {want.get(metric)}")
    return bad


def _extract(fixtures_dir: Path) -> tuple[list[dict], list[dict], GraphStore, Any]:
    tmp = tempfile.TemporaryDirectory()
    store = GraphStore(Path(tmp.name) / "eval_graph.db")
    ParserEngine().index_workspace(fixtures_dir, store)
    return store.get_all_nodes(), store.get_all_edges(), store, tmp


def evaluate_ambiguity(store: GraphStore, cases: list[dict]) -> list[dict]:
    out = []
    for case in cases:
        res = resolve_node_candidates(store, case["query"])
        ok = res.status.value == case["expect"] and len(res.candidates) >= case.get("min_candidates", 0)
        wrong_concrete = res.status == ResolutionStatus.RESOLVED and case["expect"] == "ambiguous"
        out.append({
            "query": case["query"], "expected": case["expect"], "status": res.status.value,
            "candidates": len(res.candidates), "ok": ok, "wrong_concrete": wrong_concrete,
            "known_gap": bool(case.get("known_gap")), "note": case.get("note", ""),
        })
    return out


def run_evaluation(fixtures_dir: Path, manifest_path: Path | None = None) -> dict[str, Any]:
    manifest_path = manifest_path or (fixtures_dir / "gold.json")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"verdict": "FAILED", "problems": [f"cannot read manifest: {exc}"], "families": {}}
    problems = validate_manifest(manifest)
    if problems:
        return {"verdict": "FAILED", "problems": problems, "families": {}}

    nodes, edges, store, tmp = _extract(fixtures_dir)
    try:
        families: dict[str, Any] = {}
        for name, fam in manifest["families"].items():
            prefix = fam["root"].rstrip("/") + "/"
            pred_nodes = {n["id"] for n in nodes
                          if n["node_type"] in SCORED_NODE_TYPES and str(n["path"]).startswith(prefix)}
            # An edge belongs to a family when its source is a file, or a node (e.g. a Prisma table
            # whose id carries no path), located under the family root.
            node_path = {n["id"]: str(n["path"]) for n in nodes}
            in_family = lambda i: (i.startswith("file:" + prefix) or i.split(":", 1)[-1].startswith(prefix)
                                   or node_path.get(i, "").startswith(prefix))
            pred_edges = {(e["source_id"], e["edge_type"], e["target_id"]) for e in edges
                          if in_family(e["source_id"])}
            families[name] = score_family(fam, pred_nodes, pred_edges)
        ambiguity = evaluate_ambiguity(store, manifest.get("ambiguity", []))
    finally:
        store.close() if hasattr(store, "close") else None
        tmp.cleanup()

    regressions = check_floors(families, manifest["floors"])
    hard_ambiguity_fail = [a for a in ambiguity if not a["known_gap"] and not a["ok"]]
    wrong_guesses = [a["query"] for a in ambiguity if a["wrong_concrete"]]
    blocking_wrong = [a["query"] for a in ambiguity if a["wrong_concrete"] and not a["known_gap"]]
    passed = not regressions and not hard_ambiguity_fail and not blocking_wrong
    return {
        "verdict": "PASSED" if passed else "FAILED",
        "split": manifest.get("split", "development"),
        "scope": manifest.get("scope_note", ""),
        "families": families,
        "ambiguity": ambiguity,
        "wrong_target_guesses": wrong_guesses,
        "known_gaps": [a["query"] for a in ambiguity if a["known_gap"] and not a["ok"]],
        "regressions": regressions + [f"ambiguity: {a['query']}" for a in hard_ambiguity_fail],
        "problems": [],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="AgToosa measured graph-quality evaluation (DEV-064)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--fixtures", type=Path,
                        default=Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "trusted_graph")
    parser.add_argument("--heldout", action="store_true",
                        help="Score the held-out partition (tests/fixtures/heldout_graph). Never tune parsers against it.")
    args = parser.parse_args()
    if args.heldout:
        args.fixtures = args.fixtures.parent / "heldout_graph"
    results = run_evaluation(args.fixtures)
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print(f"Verdict: {results['verdict']} (split: {results.get('split', 'development')})")
        print(f"Scope: {results.get('scope', '')}")
        for p in results["problems"]:
            print(f" ! {p}")
        for name, fam in results["families"].items():
            for kind in ("nodes", "edges"):
                s = fam[kind]
                print(f" {name:<11} {kind:<5} P={s['precision']} R={s['recall']} "
                      f"(TP={s['tp']} FP={s['fp']} FN={s['fn']}, gold={s['gold_total']})")
                if s["false_positives"]:
                    print(f"     false positives: {', '.join(s['false_positives'])}")
                if s["missed"]:
                    print(f"     missed: {', '.join(s['missed'])}")
        for a in results.get("ambiguity", []):
            tag = " (known gap)" if a["known_gap"] and not a["ok"] else ""
            print(f" ambiguity {a['query']}: {a['status']} / {a['candidates']} candidates{tag}")
        for r in results["regressions"]:
            print(f" REGRESSION: {r}")
    sys.exit(0 if results["verdict"] == "PASSED" else 1)


if __name__ == "__main__":
    main()
