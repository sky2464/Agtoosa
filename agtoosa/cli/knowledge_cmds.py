"""content, investigate and ledger commands (DEV-067, 068, 069)."""

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

from agtoosa.parser.multimodal.optional_adapters import adapter_status
from agtoosa.parser.capabilities import CAPABILITY_REGISTRY
from agtoosa.parser.multimodal.office_reader import read_content
from agtoosa.workflow import capability_ledger as cl
from agtoosa.workflow import investigation as inv
from agtoosa.workflow.output_binding import OutputLedger, bind_output


def _store(root: Path):
    db = root / ".agtoosa" / "graph.db"
    if not db.is_file():
        return None
    from agtoosa.graph.store import GraphStore
    return GraphStore(db)


def cmd_content(args: Any, root: Path) -> int:
    if getattr(args, "adapters", False) or not args.file:
        status = adapter_status()
        if args.json:
            print(json.dumps(status, indent=2))
        else:
            for a in status:
                print(f"{a['adapter']:6} {'installed' if a['installed'] else 'missing  '} {' '.join(a['extensions'])} {a['install_hint']}".rstrip())
        return 0
    target = Path(args.file)
    path = target if target.is_absolute() else root / target
    res = read_content(path, args.file)
    if args.json:
        print(json.dumps({"path": res.path, "format": res.fmt, "status": res.status, "diagnostics": res.diagnostics,
                          "sections": [s.__dict__ for s in res.sections]}, indent=2))
    else:
        print(f"{res.path} [{res.fmt}] status={res.status}")
        for d in res.diagnostics:
            print(f"  ! {d}")
        for s in res.sections[: args.limit]:
            print(f"  - {s.citation}: {s.text[:100].replace(chr(10), ' ')}")
    return 0 if res.complete else 1


def cmd_investigate(args: Any, root: Path) -> int:
    store = _store(root)
    if store is None:
        print("❌ No graph found. Run `agtoosa graph build` first.", file=sys.stderr)
        return 3
    question = " ".join(args.question)
    terms = [t for t in question.replace("?", " ").split() if len(t) > 3]
    hits, seen = [], set()
    for term in terms[:6]:
        for h in store.query_fts(term, limit=10):
            if h["id"] not in seen:
                seen.add(h["id"])
                hits.append(h)
    for h in hits:
        full = store.get_node(h["id"]) or {}
        h["metadata"] = full.get("metadata") or {}
    neighbors = {h["id"]: store.get_neighbors(h["id"]) for h in hits[:8]} if inv.is_impact_question(question) else {}
    try:
        unexamined = json.loads(store.get_metadata("parse_failures") or "[]")
    except ValueError:
        unexamined = []
    ans = inv.build_answer(question, hits, neighbors, store.get_latest_snapshot(), unexamined)
    try:
        ledger = OutputLedger(root / ".agtoosa" / "outputs.json")
        ledger.record_output(bind_output("answer", question, ans.snapshot, {c.path for c in ans.citations if c.path}))
        ledger.save()
    except OSError:
        pass
    print(json.dumps(ans.as_dict(), indent=2) if args.json else inv.render(ans))
    return 0 if ans.status == "grounded" else 1


def _evaluation(fixtures_name: str = "trusted_graph") -> dict | None:
    script = Path(__file__).resolve().parents[2] / "scripts" / "evaluate_graph_quality.py"
    if not script.is_file():
        return None
    spec = importlib.util.spec_from_file_location("evaluate_graph_quality", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fixtures = script.parent.parent / "tests" / "fixtures" / fixtures_name
    return mod.run_evaluation(fixtures) if fixtures.is_dir() else None


def _recorded_runs(root: Path) -> list[dict]:
    path = root / "docs" / "evidence" / "paired-runs.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    runs = data.get("runs") if isinstance(data, dict) else None
    return [r for r in runs if isinstance(r, dict)] if isinstance(runs, list) else []


def cmd_ledger(args: Any, root: Path) -> int:
    caps = [{"family": c.family_id, "tier": CAPABILITY_REGISTRY.effective(c.family_id)[1],
             "backend": CAPABILITY_REGISTRY.effective(c.family_id)[0],
             "limitations": c.limitations} for c in CAPABILITY_REGISTRY.list_all()]
    ledger = cl.build_ledger(caps, _evaluation(), runs=_recorded_runs(root), held_out=_evaluation("heldout_graph"))
    print(json.dumps(ledger, indent=2) if args.json else cl.render_markdown(ledger))
    return 0
