"""ingest, evidence, decide, level, override and scaffold commands (DEV-210, 218, 219, 221, 223, 254)."""

import json
import sys
from pathlib import Path
from typing import Any

from agtoosa.cli import output as out
from agtoosa.core.findings import RunResult
from agtoosa.security import approvals
from agtoosa.workflow import decision_step as ds
from agtoosa.workflow import evidence_logs as el
from agtoosa.workflow import experience as xp
from agtoosa.workflow import overrides as ov
from agtoosa.workflow import scaffold as sc
from agtoosa.workflow import stale_evidence as se

ERRORS = (el.EvidenceError, se.StaleError, xp.ExperienceError, ov.OverrideError, sc.ScaffoldError, approvals.ApprovalError, OSError, ValueError)


def _fail(msg: str) -> int:
    print(f"❌ {msg}", file=sys.stderr)
    return 3


def guarded(fn):
    def run(args: Any, root: Path) -> int:
        try:
            return fn(args, root)
        except ERRORS as exc:
            return _fail(str(exc))
    return run


def _symbols(root: Path):
    db = root / ".agtoosa" / "graph.db"
    if not db.is_file():
        return lambda f, fn: None
    from agtoosa.graph.store import GraphStore
    store = GraphStore(db)

    def symbol_finder(file: str, func: str):
        for n in store.find_nodes_by_name(func, limit=20):
            if str(n.get("path", "")).endswith(Path(file).as_posix().lstrip("./")):
                return n["id"]
        return None
    return symbol_finder


def _ingest(args: Any, root: Path) -> int:
    if len(args.items) != 2 or args.items[0] not in ("log", "ci"):
        return _fail("usage: evidence ingest log|ci FILE")
    path = Path(args.items[1])
    text = path.read_text(encoding="utf-8", errors="replace")
    run = el.ingest_text(text, args.items[0], path.name)
    run["frames"] = el.attach_symbols(run["frames"], _symbols(root))
    new = el.save_run(root, run)
    linked = [f for f in run["frames"] if f.get("symbol")]
    print(f"✅ {'Stored' if new else 'Already stored'}: {len(run['templates'])} template(s), {len(run['failures'])} failure(s), {len(run['frames'])} frame(s), {len(linked)} linked to the graph")
    for f in linked[:5]:
        print(f"  {f['file']}:{f['line']} {f['func']} -> {f['symbol']}")
    return 0


@guarded
def cmd_evidence(args: Any, root: Path) -> int:
    act = args.evidence_action
    if act == "ingest":
        return _ingest(args, root)
    if act == "search":
        res = el.search(root, " ".join(args.items))
        for r in res:
            print(f"{r['score']:.2f} x{r['count']} {r['template']}  ({r['source']})")
        if not res:
            print("No match")
        return 0
    if act == "record":
        if len(args.items) < 3:
            return _fail("usage: evidence record KEY RESULT INPUT...")
        se.record(root, args.items[0], args.items[2:], args.items[1])
        print(f"✅ Recorded {args.items[0]} against {len(args.items) - 2} input(s)")
        return 0
    if act == "forget":
        print("✅ Forgotten" if args.items and se.forget(root, args.items[0]) else "Nothing to forget")
        return 0
    items = se.stale(root)
    for s in items:
        print(f"⚠️  {s['key']} is stale: {', '.join(s['changed_inputs'])} changed (was: {s['result']})")
    print("✅ Nothing is stale" if not items else f"{len(items)} stale")
    return 1 if items else 0


@guarded
def cmd_decide(args: Any, root: Path) -> int:
    d = ds.next_decision(root, args.story)
    if args.json:
        print(json.dumps(d, indent=2, sort_keys=True))
        return 0
    print(d["question"])
    for i, o in enumerate(d["options"]):
        print(f"  {'★' if i == d['recommended'] else ' '} {i + 1}. {o['label']}: {o['consequence']}")
    print(f"Why: {d['why']}")
    return 0


@guarded
def cmd_level(args: Any, root: Path) -> int:
    if args.level_action == "set":
        xp.set_level(root, args.value)
    d = xp.load(root)
    print(f"Level: {d['level']} ({'auto' if d['auto'] else 'fixed'}); suggested from use: {xp.suggest(d['uses'])}")
    return 0


@guarded
def cmd_override(args: Any, root: Path) -> int:
    act = args.override_action
    if act == "propose":
        if len(args.items) < 3:
            return _fail("usage: override propose RULE SCOPE REASON...")
        rec = ov.propose(root, args.items[0], args.items[1], " ".join(args.items[2:]))
        print(f"📝 Proposed {rec['id']}; a person must run `agtoosa override approve {rec['id']}`")
    elif act == "approve":
        rec = ov.approve(root, args.items[0], args.days)
        print(f"✅ Approved until {rec['expires']} by {rec['approved_by']}")
    elif act == "revoke":
        ov.revoke(root, args.items[0])
        print("✅ Revoked")
    else:
        for p in ov.pending(root):
            print(f"pending  {p['id']} {p['rule']} {p['scope']}: {p['reason']}")
        for a in ov.active(root):
            print(f"active   {a['id']} {a['rule']} {a['scope']} until {a['expires']} (approved by {a['approved_by']})")
    return 0


RULES = {"AGT-PATTERN-NONE": "No architecture pattern chosen", "AGT-PATTERN-MISSING": "A layer of the pattern is missing", "AGT-PATTERN-IMPORT": "An import points outward"}


@guarded
def cmd_scaffold(args: Any, root: Path) -> int:
    if args.scaffold_action == "init":
        if len(args.items) != 2:
            return _fail("usage: scaffold init PATTERN NAME")
        print("✅ Wrote " + ", ".join(sc.init(root, args.items[0], args.items[1])))
        return 0
    if args.scaffold_action == "patterns":
        for n, p in sc.PATTERNS.items():
            print(f"{n}: {' → '.join(p['layers'])}. {p['about']}")
        return 0
    result = RunResult("scaffold", findings=sc.validate(root), rules=dict(RULES), strict=args.strict)
    result.receipt.requested = result.receipt.analyzed = 1
    if args.out_format == "text":
        args.out_format = "markdown"
    return out.emit(args, result)
