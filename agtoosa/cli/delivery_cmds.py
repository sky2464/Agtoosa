"""handoff, import, lane, registry, catalog, tracker, baseline, drift and interchange commands (DEV-234 to DEV-240)."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

from agtoosa.workflow import baseline as bl
from agtoosa.workflow import handoff as ho
from agtoosa.workflow import interchange as ix
from agtoosa.workflow import official_packs as op
from agtoosa.workflow import registry as rg
from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import spec_model as sm
from agtoosa.workflow import tracker as tk
from agtoosa.workflow import work_packages as wp

ERRORS = (ho.HandoffError, wp.LaneError, rg.RegistryError, tk.TrackerError, bl.BaselineError, ix.InterchangeError, sa.SpecError, OSError, ValueError)


def _fail(msg: str) -> int:
    print(f"❌ {msg}", file=sys.stderr)
    return 3


def _json(path: str) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def guarded(fn):
    def run(args: Any, root: Path) -> int:
        try:
            return fn(args, root)
        except ERRORS as exc:
            return _fail(str(exc))
    return run


@guarded
def cmd_handoff(args: Any, root: Path) -> int:
    if getattr(args, "session", False):
        from agtoosa.workflow import session_handoff as sh
        res = sh.write(root, notes=getattr(args, "note", None), story=getattr(args, "story", None))
        if getattr(args, "json", False):
            print(json.dumps(res, indent=2, sort_keys=True))
        else:
            print(f"✅ Session handoff written to {res['path']}\n   Next: {res['next_step']}")
        return 0
    if not args.story:
        return _fail("give a story id (agtoosa handoff DEV-n) or use --session")
    cap = ho.build(root, args.story, args.files or None, args.max_files, args.max_minutes)
    text = json.dumps(cap, indent=2, sort_keys=True) + "\n"
    out = Path(args.output) if args.output else root / ho.DIR / f"{args.story}-{cap['capsule_id']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"✅ Capsule {cap['capsule_id']} written to {out}")
    return 0


@guarded
def cmd_import(args: Any, root: Path) -> int:
    cap, env = _json(args.capsule), _json(args.result)
    res = ho.check(cap, env)
    for p in res["problems"]:
        print(f"❌ {p['kind']}: {p['detail']}")
    if args.import_action == "check" or not res["ok"]:
        print("✅ Result matches the capsule" if res["ok"] else f"{len(res['problems'])} problem(s); the task stays open")
        return 0 if res["ok"] else 1
    print(f"✅ Accepted: {ho.accept(root, cap, env).relative_to(root)}")
    return 0


@guarded
def cmd_lane(args: Any, root: Path) -> int:
    spec = sm.read(root, args.story)
    pk = spec["packages"]
    if args.lane_action == "status":
        for s in wp.status(root):
            print(f"{s['lane']}: branch {s['branch']}{' (dirty)' if s['dirty'] else ''}")
        return 0
    if not pk:
        return _fail(f"{args.story} has no work packages (add a '## Work packages' section)")
    if args.lane_action == "plan":
        p = wp.plan(root, args.story, pk)
        print(f"Mode: {p['mode']}" + (f" ({p['reason']})" if p["reason"] else ""))
        for i, lvl in enumerate(p["levels"], 1):
            print(f"  step {i}: {', '.join(lvl)}")
        return 0
    if args.lane_action == "create":
        p = wp.plan(root, args.story, pk)
        if p["mode"] == "sequential":
            print(f"Sequential fallback ({p['reason']}); no lanes created.")
            return 0
        for lvl in p["levels"]:
            for w in lvl:
                print(f"✅ {w}: {wp.create(root, args.story, w).relative_to(root)}")
        return 0
    print("Merged: " + ", ".join(wp.merge(root, args.story, pk, cleanup=args.cleanup)))
    return 0


@guarded
def cmd_registry(args: Any, root: Path) -> int:
    index = rg.load_index(root, args.index_url) if args.online else rg.official_index()
    act = args.registry_action
    if act == "list":
        have = rg.installed(root)
        names = sorted(index["packs"]) if args.online or not have else sorted(have)
        for n in sorted(index["packs"]) if args.all else names:
            e = index["packs"].get(n, have.get(n, {}))
            print(f"{'●' if n in have else '○'} {n} {e.get('version', '')} [{e.get('kind', '')}] {e.get('summary', '')}")
        return 0
    if act == "search":
        print("\n".join(rg.search(index, args.name or "")) or "No match")
        return 0
    if args.name is None:
        return _fail("give a pack name")
    plan = rg.preview(root, args.name, index)
    print(f"{args.name} {plan['version']} sha256 {plan['sha256'][:16]}… would write:")
    print("\n".join(f"  {w}" for w in plan["writes"]) + (f"\n  includes: {', '.join(plan['includes'])}" if plan["includes"] else ""))
    if act == "install":
        rg.install(root, args.name, args.yes, index)
        print("✅ Installed")
    return 0


@guarded
def cmd_catalog(args: Any, root: Path) -> int:
    idx = rg.official_index()["packs"]
    for kind, title in (("extension", "Extensions (single packs)"), ("preset", "Presets (ordered sets)")):
        print(f"## {title}")
        for n, e in idx.items():
            if e["kind"] == kind:
                inc = op.PACKS[n].get("includes")
                print(f"- {n} {e['version']}: {e['summary']}" + (f" (includes {', '.join(inc)})" if inc else ""))
    return 0


def _gh(argv, text):
    return subprocess.run(argv, input=text, text=True, capture_output=True, timeout=60).returncode


@guarded
def cmd_tracker(args: Any, root: Path) -> int:
    act = args.tracker_action
    if act == "export":
        text = json.dumps(tk.neutral(root), indent=2, sort_keys=True) + "\n"
        if args.output:
            Path(args.output).write_text(text, encoding="utf-8")
            print(f"✅ Wrote {args.output}")
        else:
            print(text, end="")
        return 0
    if act == "import":
        print(f"✅ Proposals written to {tk.import_proposals(root, _json(args.file)).relative_to(root)}; nothing was changed")
        return 0
    existing = _json(args.existing) if args.existing else []
    ops = tk.sync_plan(tk.stories(root), existing if isinstance(existing, list) else [])
    for op in ops:
        print(f"{op['op']} {op['story']}")
    if not ops:
        print("Nothing to sync.")
    if args.apply:
        if not args.repo:
            return _fail("--repo owner/name is required with --apply")
        print("✅ " + ", ".join(tk.apply_github(ops, args.repo, _gh) or ["nothing"]))
    return 0


@guarded
def cmd_baseline(args: Any, root: Path) -> int:
    print(f"✅ Baseline frozen: {bl.freeze(root).relative_to(root)}")
    return 0


@guarded
def cmd_drift(args: Any, root: Path) -> int:
    dependents = None
    db = root / ".agtoosa" / "graph.db"
    if db.is_file():
        from agtoosa.graph.store import GraphStore
        store = GraphStore(db)
        dependents = store.get_dependent_files
    res = bl.assess(root, dependents)
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        d = res["drift"]
        print(f"Since the baseline: {len(d['added'])} added, {len(d['changed'])} changed, {len(d['removed'])} removed")
        print(f"Suggested rigor: {res['rigor']} ({'; '.join(res['reasons'])})")
    return 1 if res["blocking"] else 0


@guarded
def cmd_interchange(args: Any, root: Path) -> int:
    if args.interchange_action == "export":
        m = ix.manifest_from_spec(root, args.target)
        files = ix.export(m, args.framework)
        out = Path(args.output or ".")
        for rel, text in files.items():
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
        rep = ix.loss_report(m, args.framework, ix.parse(files, args.framework))
        print(f"✅ Wrote {len(files)} file(s) under {out}")
        print("Loss report: " + ", ".join(rep["lost"]) + f" (not supported by {args.framework}: {', '.join(rep['unsupported_by_framework'])})")
        return 0
    path = ix.import_proposal(root, ix.read_dir(Path(args.target)), args.framework)
    print(f"✅ Proposal written to {path.relative_to(root)}; the plan and specs were not changed")
    return 0
