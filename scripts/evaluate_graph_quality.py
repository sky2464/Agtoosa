#!/usr/bin/env python3
"""Measured graph-quality evaluation (DEV-046, reworked by DEV-064).

Precision and recall are computed from real true-positive / false-positive /
false-negative counts against a hand-labelled gold manifest
(`tests/fixtures/trusted_graph/gold.json`), per language family, for symbol nodes
and for directed typed edges. Raw counts and the declared denominators are
reported.

Two kinds of corpus are scored and never merged:

* the smoke suites (`trusted_graph`, `heldout_graph`): one tiny fixture per family,
  labelled with their limited scope;
* the full-scope gold corpora (`gold_corpora/dev` and `gold_corpora/heldout`, DEV-276):
  independently labelled development and held-out partitions for every current family, each
  with ambiguity and negative (ghost-symbol) cases. A family missing either partition makes
  the full-scope gate fail.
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


def _gap_applies(case: dict) -> bool:
    """A declared gap holds unless the optional grammar adapter that fixes it is installed."""
    if not case.get("known_gap"):
        return False
    family = case.get("gap_unless_grammar")
    if family:
        from agtoosa.parser import grammar_adapters
        return not grammar_adapters.available(family)
    return True


def _missing_grammar(spec: dict) -> bool:
    """True for a case that only an absent optional grammar could produce (DEV-301)."""
    family = spec.get("requires_grammar")
    if not family:
        return False
    from agtoosa.parser import grammar_adapters
    return not grammar_adapters.available(family)


def evaluate_ambiguity(store: GraphStore, cases: list[dict]) -> list[dict]:
    out = []
    for case in cases:
        if _missing_grammar(case):
            continue
        res = resolve_node_candidates(store, case["query"])
        ok = res.status.value == case["expect"] and len(res.candidates) >= case.get("min_candidates", 0)
        wrong_concrete = res.status == ResolutionStatus.RESOLVED and case["expect"] == "ambiguous"
        out.append({
            "query": case["query"], "expected": case["expect"], "status": res.status.value,
            "candidates": len(res.candidates), "ok": ok, "wrong_concrete": wrong_concrete,
            "known_gap": _gap_applies(case), "note": case.get("note", ""),
            "family": case.get("family"),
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
            if _missing_grammar(fam):
                continue
            prefix = fam["root"].rstrip("/") + "/"
            pred_nodes = {n["id"] for n in nodes
                          if n["node_type"] in SCORED_NODE_TYPES and str(n["path"]).startswith(prefix)}
            # An edge belongs to a family when its source is a file, or a node (e.g. a Prisma table
            # whose id carries no path), located under the family root.
            node_path = {n["id"]: str(n["path"]) for n in nodes}
            in_family = lambda i: (i.startswith("file:" + prefix) or i.split(":", 1)[-1].startswith(prefix)
                                   or node_path.get(i, "").startswith(prefix))
            pred_edges = {(e["source_id"], e["edge_type"], e["target_id"]) for e in edges
                          if in_family(e["source_id"]) and not str(e["target_id"]).startswith("swift_call:")}
            families[name] = score_family(fam, pred_nodes, pred_edges)
        ambiguity = evaluate_ambiguity(store, manifest.get("ambiguity", []))
    finally:
        store.close() if hasattr(store, "close") else None
        tmp.cleanup()

    floors = {k: v for k, v in manifest["floors"].items() if not _missing_grammar(manifest["families"].get(k, {}))}
    regressions = check_floors(families, floors)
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


PARTITIONS = ("dev", "heldout")
FULL_SCOPE = "full-scope gold corpora (DEV-276)"


def validate_partitions(manifests: dict[str, dict[str, Any]]) -> list[str]:
    """Problems that make the full-scope corpus unusable: a family without both partitions,
    or a partition without a negative (ghost) case or an ambiguity case for a family."""
    problems: list[str] = []
    names: set[str] = set()
    for part in PARTITIONS:
        names |= set((manifests.get(part) or {}).get("families", {}))
    if not names:
        return ["full-scope corpus has no families"]
    for part in PARTITIONS:
        manifest = manifests.get(part)
        if not manifest:
            problems.append(f"{part}: partition manifest missing")
            continue
        problems += [f"{part}: {p}" for p in validate_manifest(manifest)]
        families = manifest.get("families", {})
        amb_families = {c.get("family") for c in manifest.get("ambiguity", [])}
        for name in sorted(names):
            fam = families.get(name)
            if fam is None:
                problems.append(f"{name}: missing {part} partition")
                continue
            if not (fam.get("negative_nodes") or fam.get("negative_edges")):
                problems.append(f"{name}: {part} has no negative (ghost-symbol) case")
            if name not in amb_families:
                problems.append(f"{name}: {part} has no ambiguity case")
    return problems


def run_partitioned(corpus_root: Path) -> dict[str, Any]:
    """Score every family on its development and held-out partitions (full scope)."""
    manifests: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    for part in PARTITIONS:
        try:
            manifests[part] = json.loads((corpus_root / part / "gold.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{part}: cannot read manifest: {exc}")
    problems += validate_partitions(manifests)
    result: dict[str, Any] = {"scope": FULL_SCOPE, "partitions": {}, "problems": problems, "regressions": []}
    if problems:
        result["verdict"] = "FAILED"
        return result
    for part in PARTITIONS:
        res = run_evaluation(corpus_root / part)
        res["scope_kind"] = "full"
        for name, fam in res["families"].items():
            fam["denominators"] = {
                "nodes": fam["nodes"]["gold_total"], "edges": fam["edges"]["gold_total"],
                "node_types": list(SCORED_NODE_TYPES), "edge_types": manifests[part]["families"][name]["edge_types"],
            }
            fam["unsupported"] = sorted(
                a["query"] for a in res["ambiguity"] if a["family"] == name and a["known_gap"] and not a["ok"])
        result["partitions"][part] = res
        result["regressions"] += [f"{part}: {r}" for r in res["regressions"]]
    result["verdict"] = "FAILED" if result["regressions"] else "PASSED"
    return result


def _print_families(res: dict[str, Any]) -> None:
    for name, fam in res["families"].items():
        for kind in ("nodes", "edges"):
            s = fam[kind]
            print(f" {name:<11} {kind:<5} P={s['precision']} R={s['recall']} "
                  f"(TP={s['tp']} FP={s['fp']} FN={s['fn']}, gold={s['gold_total']})")
            if s["false_positives"]:
                print(f"     false positives: {', '.join(s['false_positives'])}")
            if s["missed"]:
                print(f"     missed: {', '.join(s['missed'])}")
        if fam.get("unsupported"):
            print(f"     unsupported: {', '.join(fam['unsupported'])}")


def main() -> None:
    parser = argparse.ArgumentParser(description="AgToosa measured graph-quality evaluation (DEV-064)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--fixtures", type=Path,
                        default=Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "trusted_graph")
    parser.add_argument("--heldout", action="store_true",
                        help="Score the held-out partition (tests/fixtures/heldout_graph). Never tune parsers against it.")
    parser.add_argument("--smoke", action="store_true",
                        help="Only the limited-scope smoke suite. Its numbers are never merged into full scope.")
    args = parser.parse_args()
    if args.heldout:
        args.fixtures = args.fixtures.parent / "heldout_graph"
    smoke = run_evaluation(args.fixtures)
    smoke["scope_kind"] = "smoke"
    full = None if (args.smoke or args.heldout) else run_partitioned(args.fixtures.parent / "gold_corpora")
    verdicts = [smoke["verdict"]] + ([full["verdict"]] if full else [])
    if args.json:
        print(json.dumps({"full_scope": full, "smoke": smoke}, indent=2))
    else:
        if full:
            print(f"Full scope: {full['verdict']} ({full['scope']})")
            for p in full["problems"]:
                print(f" ! {p}")
            for part, res in full["partitions"].items():
                print(f"== {part} partition: {res['verdict']} ==")
                _print_families(res)
                for a in res["ambiguity"]:
                    tag = " (known gap)" if a["known_gap"] and not a["ok"] else ""
                    print(f" ambiguity {a['family']}/{a['query']}: {a['status']} / {a['candidates']} candidates{tag}")
            for r in full["regressions"]:
                print(f" REGRESSION: {r}")
        print(f"Smoke (limited scope, reported separately): {smoke['verdict']} (split: {smoke.get('split', 'development')})")
        print(f"Scope: {smoke.get('scope', '')}")
        for p in smoke["problems"]:
            print(f" ! {p}")
        _print_families(smoke)
        for a in smoke.get("ambiguity", []):
            tag = " (known gap)" if a["known_gap"] and not a["ok"] else ""
            print(f" ambiguity {a['query']}: {a['status']} / {a['candidates']} candidates{tag}")
        for r in smoke["regressions"]:
            print(f" REGRESSION: {r}")
    sys.exit(0 if all(v == "PASSED" for v in verdicts) else 1)

if __name__ == "__main__":
    main()
