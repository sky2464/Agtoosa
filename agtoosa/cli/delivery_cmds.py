"""handoff, import, lane, registry, catalog, tracker, baseline, drift and interchange commands (DEV-234 to DEV-240)."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict

from agtoosa.workflow import baseline as bl
from agtoosa.workflow import capsule_export as cx
from agtoosa.workflow import command_log
from agtoosa.workflow import drift_providers as dp
from agtoosa.workflow import handoff as ho
from agtoosa.workflow import interchange as ix
from agtoosa.workflow import issue_sync as isy
from agtoosa.workflow import lane_gate as lg
from agtoosa.workflow import official_packs as op
from agtoosa.workflow import plan_sync
from agtoosa.workflow import registry as rg
from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import spec_model as sm
from agtoosa.workflow import tracker as tk
from agtoosa.workflow import work_packages as wp
from agtoosa.workflow import workflow_skills as ws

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


def _capsule_action(args: Any, root: Path) -> Dict[str, Any]:
    if args.capsule_action == "pack":
        cap = ho.build(root, args.story, args.files or None, args.max_files, args.max_minutes)
        text = cx.EXPORTERS[args.format](cap)
        saved = ho.pack(root, cap)
        out = Path(args.output) if args.output else saved.with_suffix(cx.SUFFIXES[args.format])
        if out != saved:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8")
        return {"ok": True, "capsule_id": cap["capsule_id"], "capsule": str(saved), "export": str(out)}
    if args.capsule_action == "return":
        if not args.result:
            raise ho.HandoffError("give the result file: agtoosa capsule return DEV-n RESULT.json")
        return ho.take_back(root, args.story, Path(args.result))
    return ho.verify_saved(root, args.story)


def cmd_capsule(args: Any, root: Path) -> int:
    """`agtoosa capsule pack|return|verify DEV-n` over the handoff functions (DEV-336)."""
    started = time.monotonic()
    try:
        res = _capsule_action(args, root)
        code = 0 if res["ok"] else 1
    except ERRORS as exc:
        res, code = {"ok": False, "error": str(exc)}, 3
        if not args.json:
            _fail(str(exc))
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    elif code != 3:
        for p in res.get("problems", []):
            print(f"❌ {p['kind']}: {p['detail']}")
        if not res["ok"]:
            print(f"{len(res['problems'])} problem(s)" + ("; the result was not accepted" if args.capsule_action == "return" else ""))
        elif args.capsule_action == "pack":
            print(f"✅ Capsule {res['capsule_id']} packed: {res['export']}")
        elif args.capsule_action == "return":
            print(f"✅ Accepted: {res['record']}")
        else:
            print(f"✅ Unchanged: {', '.join(res['verified'])}")
    command_log.note_run(root, f"capsule {args.capsule_action}", started, code, args.story)
    return code


@guarded
def cmd_lane(args: Any, root: Path) -> int:
    if args.lane_action == "status":
        for s in wp.status(root):
            print(f"{s['lane']}: branch {s['branch']}{' (dirty)' if s['dirty'] else ''}")
        return 0
    if args.lane_action == "plan":
        packages = sm.read(root, args.story)["packages"]
        if not packages:
            return _fail(f"{args.story} has no work packages (add a '## Work Packages' section)")
        p = wp.plan(root, args.story, packages)
        if p["fallback"]:
            print(p["fallback"]["message"])
        print(f"Mode: {p['mode']}" + (f" ({p['reason']})" if p["reason"] else ""))
        for i, lvl in enumerate(p["levels"], 1):
            print(f"  step {i}: {', '.join(lvl)}")
        for issue in p["issues"]:
            print(f"  separate: {issue['reason']}")
        return 0
    if args.lane_action == "create":
        res = lg.open_wave(root, args.story)
        if res["fallback"]:
            from agtoosa.cli.build_cmd import report_fallback
            return report_fallback(res["fallback"])
        if not res["lanes"]:
            print("Every work package is merged.")
            return 0
        for issue in res["issues"]:
            print(f"Separate waves: {issue['reason']}")
        print(f"Wave {res['wave']} of {res['of']}:")
        for lane in res["lanes"]:
            print(f"✅ {lane['package']}: {lane['path']}{'' if lane['created'] else ' (already open)'}\n   handoff: {lane['pack']}")
        print(f"Start one agent per lane. When each has committed its work: agtoosa lane merge {args.story}")
        return 0
    res = lg.merge(root, args.story, cleanup=args.cleanup)
    print("Merged: " + (", ".join(res["merged"]) or "nothing new"))
    if res["waiting"]:
        print(f"Waiting: {', '.join(res['waiting'])}. Next: agtoosa graph build, then agtoosa lane create {args.story}")
    else:
        print(f"Every work package is merged. Tick the finished tasks with agtoosa build {args.story} --done.")
    return 0


def _registry_validate(args: Any, root: Path) -> int:
    if args.name in {p.name for p in op.pack_folders()}:
        folder = op.PACKS_DIR / args.name
    else:
        folder = root / args.name if args.name else None
    rows = rg.validate(folder)
    bad = [r for r in rows if r["problems"]]
    if args.json:
        print(json.dumps({"ok": not bad, "packs": rows}, indent=2))
        return 1 if bad else 0
    for r in rows:
        print(f"{'❌' if r['problems'] else '✅'} {r['name']} {r['version']} ({r['files']} files)")
        for problem in r["problems"]:
            print(f"   - {problem}")
    print(f"{len(rows) - len(bad)} of {len(rows)} packs are valid")
    return 1 if bad else 0


@guarded
def cmd_registry(args: Any, root: Path) -> int:
    if args.registry_action == "validate":
        return _registry_validate(args, root)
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
    res = subprocess.run(argv, input=text, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=120)
    return res.returncode, res.stdout


def _show_sync(plan, stories) -> None:
    for op in plan["ops"]:
        payload = op["payload"]
        where = f"#{op['number']}" if "number" in op else f"\"{payload['title']}\""
        changes = [f"close as {payload['state_reason']}" if payload.get("state") == "closed" else "reopen" if "state" in payload else "",
                   *[k for k in ("title", "labels", "body") if k in payload and op["op"] == "update"]]
        print(f"{op['op']} {op['story']} {where}" + (": " + ", ".join(c for c in changes if c) if op["op"] == "update" else ""))
    for p in plan["proposals"]:
        detail = f" \"{p['github']}\"" if p.get("github") else ""
        print(f"PROPOSAL {p['kind']} {p['story'] or '-'} #{p['number']}{detail}")
    for r in plan["review"]:
        print(f"REVIEW {r['story']} \"{r['title']}\" may already be: " +
              "; ".join(f"#{c['number']} ({c['state']}) \"{c['title']}\"" for c in r["candidates"]))
    for sid, s in stories.items():
        if "spec_disagrees" in s:
            print(f"NOTE {sid}: the Master-Plan says {s['status']}, its spec says {s['spec_disagrees']}; the Master-Plan wins")
    if not any(plan.values()):
        print("Nothing to sync.")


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
    if act == "enable":
        res = ws.install_workflows(root, optional=["ag-sync"])
        for path in res["skipped_user_files"]:
            print(f"⚠️  Kept your own file: {path}")
        print("✅ /ag-sync is installed for this project. Nothing runs it unless you do.")
        return 0
    link = {}
    for pair in args.link:
        m = re.fullmatch(r"(DEV-\d+[a-z]?)=#?(\d+)", pair)
        if not m:
            return _fail("--link takes DEV-n=NUMBER")
        link[m.group(1)] = int(m.group(2))
    if args.apply and args.existing:
        return _fail("--apply reads the live issues; drop --existing")
    repo = "" if args.existing else isy._check_repo(args.repo) if args.repo else isy.detect_repo(_gh)
    issues = _json(args.existing) if args.existing else isy.fetch(repo, _gh)
    stories = isy.plan_stories(root)
    plan = isy.build(stories, issues, args.decline, link, args.create)
    _show_sync(plan, stories)
    if not args.apply:
        print(f"\nPreview only: {len(plan['ops'])} change(s), {len(plan['proposals'])} proposal(s), {len(plan['review'])} to review.")
        return 0
    done = isy.apply(plan["ops"], repo, _gh)
    plan_sync.sync_safely(root, "tracker")
    print(f"\n✅ Applied {len(done)} change(s) to {repo}.")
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
    provider = getattr(args, "provider", None)
    started = time.monotonic()
    res = dp.assess_with(root, provider, dependents) if provider else bl.assess(root, dependents)
    saved = dp.save_report(root, res) if provider else None
    command_log.note_run(root, "drift assess", started, 0)
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        d = res["drift"]
        print(f"Since the baseline: {len(d['added'])} added, {len(d['changed'])} changed, {len(d['removed'])} removed")
        print(f"Suggested rigor: {res['rigor']} ({'; '.join(res['reasons'])})")
        if saved:
            print(f"✅ Report: {saved.relative_to(root).as_posix()}")
    return 1 if res["blocking"] else 0


@guarded
def cmd_interchange(args: Any, root: Path) -> int:
    if args.interchange_action == "export":
        m = ix.manifest_from_spec(root, args.target)
        files = ix.export(m, args.framework)
        rep = ix.loss_report(m, args.framework, ix.parse(files, args.framework))
        out = Path(args.output or ".")
        for rel, text in files.items():
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
        print(f"✅ Wrote {len(files)} file(s) under {out}")
        print("Loss report: " + ", ".join(rep["lost"]) + f" (not supported by {args.framework}: {', '.join(rep['unsupported_by_framework'])})")
        return 0
    path = ix.import_proposal(root, ix.read_dir(Path(args.target)), args.framework)
    print(f"✅ Proposal written to {path.relative_to(root)}; the plan and specs were not changed")
    return 0
