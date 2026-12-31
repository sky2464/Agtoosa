"""``agtoosa scenario``, ``proof`` and ``product-truth`` (DEV-336). Exit codes: 0 good, 1 a problem was found, 3 unusable input."""

import json
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

from agtoosa.core.evidence import EvidenceError
from agtoosa.core.schema_check import SchemaError
from agtoosa.graph.store import GraphStore
from agtoosa.workflow import auto_refresh, command_log, product_truth, project_state, proof_graph, scenario_run

ERRORS = (scenario_run.ScenarioError, product_truth.ClaimError, EvidenceError, SchemaError, OSError)
MARKS = {"passed": "✅", "failed": "❌", "skipped": "⏭️ ", "fresh": "✅", "stale": "❌", "gone": "❌"}
Outcome = Tuple[int, Dict[str, Any], List[str]]


def _finish(args: Any, root: Path, command: str, story: str, work: Callable[[], Outcome]) -> int:
    """Run, print as text or JSON, and leave one line in the run log."""
    started = time.monotonic()
    try:
        code, doc, lines = work()
    except ERRORS as exc:
        code, doc, lines = 3, {"ok": False, "error": str(exc)}, []
        if not args.json:
            print(f"❌ {exc}", file=sys.stderr)
    if args.json:
        print(json.dumps(doc, indent=2))
    elif lines:
        print("\n".join(lines))
    command_log.note_run(root, command, started, code, story)
    return code


def cmd_scenario(args: Any, root: Path) -> int:
    def rows(report: Dict[str, Any]) -> List[str]:
        return [f"{MARKS[r['status']]} {r['scenario']} / {r['check']}{' (' + r['platform'] + ')' if r.get('platform') else ''}: {r['detail']}"
                for r in report["results"]]

    def work() -> Outcome:
        corpus, digest = scenario_run.load_corpus(Path(args.corpus) if args.corpus else None)
        if args.scenario_action == "verify":
            res = scenario_run.verify_run(root, corpus, digest)
            return (0 if res["ok"] else 1), res, [f"❌ {p}" for p in res["problems"]] or ["✅ The saved run still holds"]
        report = scenario_run.run_corpus(root, corpus, digest)
        path = scenario_run.save_run(root, report)
        verdict = "✅ Scenarios passed" if report["passed"] else "❌ Scenarios did not pass"
        return (0 if report["passed"] else 1), report, rows(report) + [f"{verdict}; report in {path.relative_to(root).as_posix()}"]

    return _finish(args, root, f"scenario {args.scenario_action}", "", work)


def cmd_proof(args: Any, root: Path) -> int:
    def work() -> Outcome:
        res = proof_graph.verify(root, args.story, strict=getattr(args, "strict", False))
        lines = [f"❌ {p['kind']}: {p['detail']}" for p in res["problems"]]
        if res["unproven"]:
            lines.append(f"⚠️  No recorded run: {', '.join(res['unproven'])}")
        lines.append("File integrity: " + ("Every recorded hash matches" if res["integrity_ok"] else "not verified"))
        lines.append(f"Execution: {'passed' if res['execution_ok'] else 'not passed'}; "
                     f"coverage: {'complete' if res['coverage_ok'] else 'incomplete'}; graph in {res['graph']}")
        return (0 if res["ok"] else 1), res, lines

    return _finish(args, root, "proof verify", args.story, work)


def _current_nodes(root: Path) -> List[Dict[str, Any]]:
    """Code graph nodes that match the files on disk; a stale graph would hash the wrong lines."""
    store = project_state.open_store(root)
    if not isinstance(store, GraphStore):
        raise product_truth.ClaimError("no code graph; run `agtoosa graph build` first")
    if auto_refresh.changed_files(root, store):
        auto_refresh.refresh_for_read(root, store, announce=False)
        if auto_refresh.changed_files(root, store):
            raise product_truth.ClaimError("the code graph is out of date; run `agtoosa graph build` first")
    return store.get_all_nodes()


def cmd_product_truth(args: Any, root: Path) -> int:
    def work() -> Outcome:
        if args.truth_action == "accept":
            if not args.claim:
                raise product_truth.ClaimError("name the claim to accept")
            path = product_truth.accept_claim(root, args.claim, _current_nodes(root))
            return 0, {"ok": True, "accepted": args.claim}, [f"✅ {args.claim} accepted in {path.relative_to(root).as_posix()}"]
        needs_graph = any(c["kind"] == "symbol" for c in product_truth.read_claims(root)["claims"])
        res = product_truth.assess_claims(root, _current_nodes(root) if needs_graph else [])
        lines = [f"{MARKS[r['state']]} {r['id']}: {r['state']} ({r['target']})" for r in res["claims"]]
        if not res["ok"]:
            lines.append("Read each claim and its code again, then run `agtoosa product-truth accept ID`, or change the claim.")
        return (0 if res["ok"] else 1), res, lines or ["No claims recorded."]

    return _finish(args, root, f"product-truth {args.truth_action}", "", work)
