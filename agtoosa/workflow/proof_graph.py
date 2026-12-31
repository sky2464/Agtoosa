"""Rebuild the proof graph of a story and compare every hash in it with the files now (DEV-336).

The graph links a story to its criteria, each criterion to the newest recorded run, and each run to the files it
cited. It is derived from the evidence ledger on every call, so an edited graph file cannot hide a changed input. The
``local-hash`` provider compares SHA-256 hashes on this machine; it shows that something changed, not who changed it.
"""

import datetime
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from agtoosa.core import evidence as ev
from agtoosa.core import schema_check
from agtoosa.core.security import is_safe_path

DIR = Path(".agtoosa") / "proof"
PROVIDER = "local-hash"


def rebuild(root: Path, story: str) -> Tuple[Dict[str, Any], List[Dict[str, str]], List[str]]:
    """The graph, the problems found in it, and the criteria no recorded run covers."""
    current = ev.spec_fingerprint(ev._spec_path(root, story).read_text(encoding="utf-8"))
    ledger = ev._read_ledger(root, story)
    nodes: List[Dict[str, Any]] = [{"id": story, "type": "story", "spec": current}]
    edges: List[Dict[str, str]] = []
    problems: List[Dict[str, str]] = []
    unproven: List[str] = []
    artifacts: Dict[str, str] = {}
    for item in ev.obligations(root, story):
        criterion = item["id"]
        nodes.append({"id": f"{story}/{criterion}", "type": "criterion"})
        edges.append({"from": story, "to": f"{story}/{criterion}", "type": "has-criterion"})
        runs = [e for e in ledger if e.get("criterion") == criterion and e.get("kind") == "run"]
        if not runs:
            unproven.append(criterion)
            continue
        last = runs[-1]
        run_id = f"{story}/{criterion}/run-{len(runs)}"
        nodes.append({"id": run_id, "type": "command-run", "ref": str(last.get("command")), "exit_code": last.get("exit_code"),
                      "spec": str(last.get("spec"))})
        edges.append({"from": f"{story}/{criterion}", "to": run_id, "type": "verified-by"})
        if last.get("exit_code") != 0:
            problems.append({"kind": "failed-run", "detail": f"{criterion}: its newest run exited {last.get('exit_code')}"})
        if last.get("spec") != current:
            problems.append({"kind": "spec-changed", "detail": f"{criterion}: the spec changed after its newest run"})
        for rel, recorded in sorted((last.get("files") or {}).items()):
            actual = ev.file_sha256(root, rel) if is_safe_path(root / rel, root) else None
            node_id = f"file:{rel}"
            if artifacts.setdefault(node_id, recorded) != recorded:  # two runs saw different content
                node_id = f"file:{rel}@{str(recorded)[:12]}"
            if node_id not in {n["id"] for n in nodes}:
                nodes.append({"id": node_id, "type": "artifact", "ref": rel, "sha256": recorded, "actual_sha256": actual})
            edges.append({"from": run_id, "to": node_id, "type": "cites"})
            if actual != recorded:
                state = "is missing" if actual is None else "changed"
                problems.append({"kind": "hash-mismatch", "detail": f"{criterion}: {rel} {state} since its newest run"})
    graph = {"version": 1, "story": story, "provider": PROVIDER, "nodes": nodes, "edges": edges,
             "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    return graph, problems, unproven


def verify(root: Path, story: str, *, strict: bool = False) -> Dict[str, Any]:
    """Rebuild, save the graph and report. A story with no recorded run at all has nothing to verify and fails."""
    graph, problems, unproven = rebuild(root, story)
    if not any(n["type"] == "command-run" for n in graph["nodes"]):
        problems.append({"kind": "no-evidence", "detail": f"{story} has no recorded run; see `agtoosa evidence run`"})
    kinds = {p["kind"] for p in problems}
    integrity_ok = not kinds.intersection({"hash-mismatch", "no-evidence"})
    execution_ok = not kinds.intersection({"failed-run", "no-evidence"})
    coverage_ok = not unproven and not kinds.intersection({"spec-changed", "no-evidence"})
    if strict and unproven:
        problems.append({"kind": "missing-run", "detail": "No recorded run: " + ", ".join(unproven)})
    schema_check.require_contract("proof-graph", graph)
    path = root / DIR / f"{story}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"ok": not problems, "story": story, "graph": path.relative_to(root).as_posix(), "problems": problems, "unproven": unproven,
            "integrity_ok": integrity_ok, "execution_ok": execution_ok, "coverage_ok": coverage_ok,
            "artifacts": sum(n["type"] == "artifact" for n in graph["nodes"])}
