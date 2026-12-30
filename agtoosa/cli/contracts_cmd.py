"""``agtoosa contracts list|check``: the published file formats and a checker for any file in one of them (DEV-335)."""

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import schema_check as sc
from agtoosa.graph import export as graph_export
from agtoosa.workflow import baseline, command_log, drift_providers, handoff, interchange, product_truth, proof_graph, scenario_run

GRAPH = "graph"
FAILED, UNREADABLE = 1, 3


def _known_artifacts(root: Path) -> List[Path]:
    """Files Agtoosa itself has written in this workspace. A graph over the size limit was checked when it was written."""
    found = [root / baseline.BASELINE, root / graph_export.BUNDLE_DIRNAME / "graph.json"]
    found = [p for p in found if p.name != "graph.json" or not p.is_file() or p.stat().st_size <= sc.MAX_BYTES]
    found += [root / drift_providers.REPORT, root / scenario_run.REPORT, root / product_truth.CLAIMS]
    found += sorted((root / proof_graph.DIR).glob("*.json"))
    found += sorted((root / handoff.DIR).glob("*.json")) + sorted((root / interchange.PROPOSALS).glob("interchange-*.json"))
    return [p for p in found if p.is_file()]


def _is_graph(doc: Any) -> bool:
    return isinstance(doc, dict) and "schema_version" in doc and ("nodes" in doc or "edges" in doc)


def _examine(path: Path, contract: Optional[str]) -> Dict[str, Any]:
    row: Dict[str, Any] = {"file": str(path), "contract": contract, "ok": False, "error": "", "exit_code": UNREADABLE}
    try:
        doc = sc.read_artifact(path)
        name = contract or (GRAPH if _is_graph(doc) else sc.guess_contract(doc))
        if name is None:
            raise sc.ArtifactError("not a format Agtoosa publishes; name one with --contract (see agtoosa contracts list)")
        row["contract"] = name
        if name == GRAPH:
            graph_export.load_graph_document(path)
        else:
            sc.require_contract(name, doc)
        row.update(ok=True, exit_code=0)
    except sc.ArtifactError as exc:
        row["error"] = str(exc)
    except (sc.SchemaError, graph_export.BundleSchemaError) as exc:
        row.update(error=str(exc), exit_code=FAILED)
    except OSError as exc:
        row["error"] = type(exc).__name__
    return row


def _list(as_json: bool) -> int:
    rows = [{"contract": n, "title": sc.contract_schema(n)["title"], "description": sc.contract_schema(n)["description"],
             "schema": str(sc.CONTRACT_DIR / f"{n}{sc.SUFFIX}")} for n in sc.contract_names()]
    print(json.dumps({"contracts": rows}, indent=2) if as_json else "\n".join(f"{r['contract']}: {r['description']}" for r in rows))
    return 0


def cmd_contracts(args: Any, root: Path) -> int:
    if args.contracts_action == "list":
        return _list(args.json)
    started = time.monotonic()
    if args.file:
        given = Path(args.file)
        paths = [given if given.is_absolute() or given.exists() else root / given]
    else:
        paths = _known_artifacts(root) + [sc.CORPUS_PATH]
    rows = [_examine(p, args.contract if args.file else None) for p in paths]
    code = max(r["exit_code"] for r in rows)
    if args.json:
        print(json.dumps({"ok": code == 0, "files": rows}, indent=2))
    else:
        for r in rows:
            print(f"✅ {r['file']} matches {r['contract']}" if r["ok"] else f"❌ {r['file']}: {r['error']}")
    command_log.note_run(root, "contracts check", started, code)
    return code
