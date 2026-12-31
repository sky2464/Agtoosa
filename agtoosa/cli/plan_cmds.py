"""``agtoosa plan ...``: dependencies, schedule, capacity, views, estimates, what-if, import/export, report, rules, advice."""

import datetime
import json
import sys
from pathlib import Path
from typing import Any, Dict

from agtoosa.security import approvals
from agtoosa.workflow import plan_advice as adv
from agtoosa.workflow import plan_io as pio
from agtoosa.workflow import plan_report as prep
from agtoosa.workflow import plan_rules as prl
from agtoosa.workflow import planning as pl
from agtoosa.workflow import project_manager as pm
from agtoosa.workflow import run_queue as rq

ACTIONS = ["init", "sync", "check", "schedule", "capacity", "view", "set", "import", "export", "estimate", "errors", "what-if", "forecast", "report", "rules", "advise", "reconcile", "act", "check-parallel"]


def _out(args: Any, data: Any, text: str) -> None:
    print(json.dumps(data, indent=2, sort_keys=True, default=str) if args.json else text, end="" if text.endswith("\n") and not args.json else "\n")


def _date(value: Any) -> datetime.date:
    return pl._day(value, "date") if value else datetime.date.today()


def cmd_plan(args: Any, root: Path) -> int:
    try:
        return _run(args, root)
    except (pl.PlanError, OSError, ValueError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 3


def _run(args: Any, root: Path) -> int:
    act, rest = args.plan_action, list(args.items or [])
    if act == "check-parallel":
        return _check_parallel(args, root, rest)
    if act == "init":
        if (root / pl.PLAN).exists():
            raise pl.PlanError(f"{pl.PLAN} already exists; not overwriting")
        pl.save(root, pl.empty())
        print(f"✅ Wrote {pl.PLAN}")
        return 0
    if act == "import" and args.undo:
        print(f"✅ Undid import {pio.undo(root)}")
        return 0
    if act == "rules" and rest[:1] == ["run"]:
        return _rules(args, root)
    if act == "sync":
        from agtoosa.workflow import plan_sync
        res = plan_sync.sync(root, trigger=getattr(args, "trigger", None) or "cli", write=not args.dry_run)
        if args.dry_run:
            text = f"🔍 Dry run: {len(res['changed'])} story(s) would change ({res['stories']} total); nothing was written\n"
        elif res["created"]:
            text = f"✅ Created {pl.PLAN} with {res['stories']} stories\n"
        elif res["written"]:
            text = f"✅ Synced {pl.PLAN}: {len(res['changed'])} story(s) changed ({res['stories']} total)\n"
        else:
            text = f"✅ {pl.PLAN} is up to date ({res['stories']} stories)\n"
        _out(args, {k: v for k, v in res.items() if k != "plan"}, text)
        return 0
    plan = pl.load(root)
    start = _date(args.start)
    if act == "check":
        pl.order(plan)
        if not plan["stories"]:
            print(f"⚠️  Nothing was checked: {pl.PLAN} holds no stories. Fill it from the specs and the Master-Plan with: agtoosa plan sync")
            return 0
        print(f"✅ Plan is valid: {len(plan['stories'])} stories, no dependency cycles")
        return 0
    if act == "schedule":
        s = pl.schedule(plan, start)
        rows = {k: {"start": str(v["start"]), "finish": str(v["finish"]), "days": v["days"], "critical": v["critical"],
                    "unestimated": v["unestimated"]} for k, v in s["rows"].items() if not v["done"]}
        text = "\n".join(f"{k:<9}{v['start']} -> {v['finish']}{' *' if v['critical'] else ''}{' (no estimate, assumed 1 day)' if v['unestimated'] else ''}"
                         for k, v in sorted(rows.items(), key=lambda kv: (kv[1]["start"], kv[0]))) + f"\nCritical path: {' -> '.join(s['critical_path']) or 'none'}\n"
        _out(args, {"rows": rows, "critical_path": s["critical_path"], "finish": str(s["finish"])}, text)
        return 0
    if act == "capacity":
        end = _date(args.end) if args.end else start + datetime.timedelta(days=13)
        c = pl.capacity(plan, start, end)
        text = "\n".join(f"{n}: {p['load_days']} of {p['available_days']} days ({'OVERLOADED' if p['overloaded'] else 'ok'})"
                         + (f"; unestimated: {', '.join(p['unestimated'])}" if p["unestimated"] else "") for n, p in c["people"].items()) + "\n"
        _out(args, c, text or "No people in the plan.\n")
        return 0
    if act == "view":
        print(pl.view(plan, rest[0] if rest else "list", start), end="")
        return 0
    if act == "set":
        return _set(args, root, plan, rest)
    if act == "import":
        if not rest:
            raise pl.PlanError("give a file to import")
        overrides = dict(m.split("=", 1) for m in (args.map or []) if "=" in m)
        res = pio.preview(root, Path(rest[0]), overrides) if args.dry_run else pio.apply(root, Path(rest[0]), overrides)
        verb = "Would import" if args.dry_run else "Imported"
        print(f"{verb} {len(res['stories'])} of {res['rows']} rows" + ("" if args.dry_run else f" (undo with: agtoosa plan import --undo; import {res['import_id']})"))
        for bad in res["invalid"]:
            print(f"  skipped row {bad['row']}: {bad['reason']}")
        if res["dropped_columns"]:
            print("Loss report, columns not imported: " + ", ".join(res["dropped_columns"]))
        if res["injection_signals"]:
            print(f"⚠️  {res['injection_signals']} instruction-like phrase(s) found in imported text; it is stored as data only")
        return 0
    if act == "export":
        text = pio.export(plan, args.format)
        if args.output:
            Path(args.output).write_text(text, encoding="utf-8")
            print(f"✅ Wrote {args.output}")
        else:
            print(text, end="")
        return 0
    if act == "estimate":
        if not rest:
            raise pl.PlanError("give a story id")
        s = pl.suggest_estimate(plan, rest[0])
        _out(args, s, f"{s['story']}: " + (f"suggest {s['suggestion']:g} days" if s["suggestion"] is not None else "no suggestion") + f" ({s['reason']}); sources: {', '.join(s['sources']) or 'none'}\n")
        return 0
    if act == "errors":
        e = pl.estimate_error(plan)
        _out(args, e, f"{e['samples']} finished stories with estimate and actual; mean absolute error {e['mean_abs_error_pct']}%, bias {e['bias_pct']}%\n")
        return 0
    if act == "what-if":
        w = pl.what_if(plan, start, args.slip, args.drop, args.add)
        lines = [f"Finish: {w['finish_before']} -> {w['finish_after']}", "Critical path: " + " -> ".join(w["critical_path_after"])]
        lines += [f"  {c['story']}: {c['before']} -> {c['after']}" for c in w["changed"]]
        if w["overloaded"]:
            lines.append("Overloaded: " + ", ".join(w["overloaded"]))
        _out(args, w, "\n".join(lines) + "\n")
        return 0
    if act == "forecast":
        from agtoosa.workflow import plan_forecast as pf
        seed = getattr(args, "seed", None)
        rounds = getattr(args, "rounds", None)
        res = pf.forecast(plan, start, seed=pf.DEFAULT_SEED if seed is None else seed,
                          rounds=pf.DEFAULT_ROUNDS if rounds is None else rounds)
        if res["insufficient_history"]:
            lines = [f"⚠️  {res['message']}.", f"Existing schedule finish: {res['schedule_finish']}",
                     "Critical path: " + (" -> ".join(res["critical_path"]) or "none")]
            for sid, row in sorted(res["schedule"]["rows"].items()):
                lines.append(f"  {sid:<9}{row['start']} -> {row['finish']}"
                             + (" *" if row["critical"] else ""))
            text = "\n".join(lines) + "\n"
        else:
            lines = [f"📅 Finish forecast (seed {res['seed']}, sample size {res['sample_size']}, "
                     f"{res['rounds']} rounds):",
                     f"  50% finish by {res['p50']}",
                     f"  80% finish by {res['p80']}",
                     f"  Existing schedule finish: {res['schedule_finish']}"]
            text = "\n".join(lines) + "\n"
        _out(args, {k: v for k, v in res.items() if k not in ("schedule", "ratio_samples")}, text)
        return 0
    if act == "reconcile":
        return _reconcile(args, root, plan)
    if act == "act":
        return _act(args, root, plan, rest)
    if act == "report" and args.digest:
        events = _events(args, root)
        rep = pm.digest(plan, datetime.date.today(), pm.activity(events), weekly=args.weekly, needs_human=pm.pending_cards(root))
        _out(args, rep, pm.digest_markdown(rep))
        return 0
    if act == "report":
        if not args.since:
            raise pl.PlanError("--since <date|ref> is required")
        rep = prep.build(root, args.since)
        _out(args, rep, prep.markdown(rep))
        return 0
    if act == "advise":
        return _advise(args, root, plan, start)
    raise pl.PlanError(f"unknown plan action {act}")


def _check_parallel(args: Any, root: Path, rest: list) -> int:
    """Which work packages of a story can be built at the same time (DEV-340). Exit code 1 on a broken table."""
    from agtoosa.workflow import next_router, spec_model, work_packages
    if bool(rest) == bool(args.all):
        raise pl.PlanError("usage: plan check-parallel DEV-123, or plan check-parallel --all")
    snapshot = work_packages.graph_snapshot(root)
    stories = next_router.backlog(next_router.load_stories(root)) if args.all else []
    results = []
    for sid in [s.id for s in stories if s.has_spec] or rest:
        results.append(work_packages.check_parallel(root, sid, spec_model.read(root, sid)["packages"], snapshot))
    lines = []
    for res in results:
        lines.append(f"{res['story']}: {res['parallel']}" + (f" ({res['packages']} packages)" if res["packages"] else ""))
        lines += [f"  ❌ {error}" for error in res["errors"]]
        lines += [f"  wave {n}: {', '.join(wave)}" for n, wave in enumerate(res["waves"], 1)] if res["packages"] > 1 else []
        lines += [f"  separate waves: {issue['reason']}" for issue in res["issues"]]
    if snapshot is None and any(res["packages"] > 1 for res in results):
        lines.append("⚠️  No code graph, so only file ownership was checked. Run: agtoosa graph build")
    _out(args, {"stories": results}, "\n".join(lines or ["No open stories."]) + "\n")
    return 1 if any(res["errors"] for res in results) else 0


def _events(args: Any, root: Path) -> Dict[str, Any]:
    if args.events:
        doc = json.loads(Path(args.events).read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            raise pl.PlanError("--events must be a JSON object")
        if "pulls" in doc or "runs" in doc:
            gh = pm.normalize_github(doc.get("pulls", []), doc.get("runs", []))
            return dict(gh, commits=doc.get("commits", []) or pm.git_events(root)["commits"])
        return doc
    return pm.git_events(root)


def _limits(args: Any, root: Path) -> Dict[str, bool]:
    return {"paused": bool(rq.status(root)["paused"]), "breaker_open": bool(args.breaker_open)}


def _reconcile(args: Any, root: Path, plan: Dict[str, Any]) -> int:
    if args.undo:
        res = pm.undo_run(root)
        print(f"✅ Undid reconcile run {res['run_id']}" + "".join(f"\n  left alone: {s}" for s in res["skipped"]))
        return 0
    res = pm.run_reconcile(root, plan, _events(args, root), write=bool(args.apply), **_limits(args, root))
    lines = [f"{c['story']} {c['field']}: {c['old']} -> {c['new']} (source: {c['source']})" for c in res["changes"]] or ["The plan already matches the events."]
    lines += [f"Unknown story in events (not added): {s}" for s in res["unknown_stories"]]
    lines += [f"⚠️  Not written: {r}" for r in res["refused"]]
    if res["written"]:
        lines.append(f"✅ Plan updated (undo with: agtoosa plan reconcile --undo; run {res['run_id']})")
    elif res["changes"] and not res["refused"]:
        lines.append("Dry run; add --apply to write these changes.")
    _out(args, {k: v for k, v in res.items() if k != "plan"}, "\n".join(lines) + "\n")
    return 1 if res["refused"] else 0


def _act(args: Any, root: Path, plan: Dict[str, Any], rest: list) -> int:
    if len(rest) < 2:
        raise pl.PlanError("usage: plan act ACTION TARGET [--approve]; actions: " + ", ".join(pm.AUTOMATIC_ACTIONS + pm.GATED_ACTIONS))
    human = bool(args.approve) and approvals.caller_identity() == approvals.HUMAN
    if args.approve and not human:
        print("⚠️  --approve counts only from a person at an interactive terminal; treating this as not approved.")
    res = pm.run_action(root, plan, rest[0], rest[1], approved_by_human=human, **_limits(args, root))
    detail = res.get("file") or res.get("question") or res.get("note") or "; ".join(res.get("reasons", []))
    _out(args, res, f"{res['status']}: {rest[0]} {rest[1]} ({detail})\n")
    return 1 if res["status"] == "refused" else 0


def _set(args: Any, root: Path, plan: Dict[str, Any], rest: list) -> int:
    if len(rest) < 2:
        raise pl.PlanError("usage: plan set DEV-123 key=value ... (keys: title status assignee estimate actual due depends_on tags)")
    sid = rest[0]
    story = plan["stories"].setdefault(sid, {"title": "", "status": "backlog"})
    origins = story.get("origins")
    if not isinstance(origins, dict):
        origins = {}
        story["origins"] = origins
    for kv in rest[1:]:
        if "=" not in kv:
            raise pl.PlanError(f"'{kv}' is not key=value")
        k, v = kv.split("=", 1)
        if k in ("estimate", "actual"):
            story[k] = float(v) if v else None
        elif k in ("depends_on", "tags"):
            story[k] = [x for x in v.split(",") if x]
        elif k in ("title", "status", "assignee", "due", "start"):
            story[k] = v
        else:
            raise pl.PlanError(f"unknown key '{k}'")
        origins[k] = "person"
    pl.order(plan)
    pl.save(root, plan)
    print(f"✅ Updated {sid}")
    return 0


def _rules(args: Any, root: Path) -> int:
    new = pl.load(root)
    old = prl.load_snapshot(root)
    today = datetime.date.today()
    if not old:
        if not args.dry_run:
            prl.save_snapshot(root, new)
        print("First run: recorded the current plan as the baseline; no rules fired.")
        return 0
    res = prl.run(root, old, new, today, dry_run=args.dry_run)
    if not res["enabled"]:
        print("Rules are off (set \"enabled\": true in docs/plan/rules.json to opt in).")
        return 0
    for r in res["results"]:
        print(f"- {r['rule']}: {r['result']}")
    if not res["results"]:
        print("No rules fired.")
    if not args.dry_run:
        pl.save(root, res["plan"])
        prl.save_snapshot(root, res["plan"])
    return 0


def _advise(args: Any, root: Path, plan: Dict[str, Any], start: datetime.date) -> int:
    if args.accept or args.ignore:
        item = adv.decide(root, plan, start, args.accept or args.ignore, "accepted" if args.accept else "ignored")
        print(f"✅ {'Accepted' if args.accept else 'Ignored'}: {item['text']}")
        if args.accept:
            print("The plan was not changed; make the edit yourself with 'agtoosa plan set'.")
        return 0
    items = adv.pending(root, plan, start)
    _out(args, items, "\n".join(f"[{i['id']}] {i['kind']}: {i['text']} (basis: {i['evidence']})" for i in items) + ("\n" if items else "No open suggestions.\n"))
    return 0
