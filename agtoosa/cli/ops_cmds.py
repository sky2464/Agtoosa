"""Operations commands: economics, queue, live-status, maintainer, agent-memory (DEV-248 to DEV-252). All local, no network."""

import datetime
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

from agtoosa.workflow import agent_memory as am
from agtoosa.workflow import economics as ec
from agtoosa.workflow import live_status as ls
from agtoosa.workflow import maintainer as mt
from agtoosa.workflow import planning as pl
from agtoosa.workflow import project_manager as pm
from agtoosa.workflow import run_queue as rq


def _fail(msg: str) -> int:
    print(f"❌ {msg}", file=sys.stderr)
    return 3


def _dump(args: Any, data: Dict[str, Any]) -> None:
    print(json.dumps(data, indent=2, sort_keys=True))


def cmd_economics(args: Any, root: Path) -> int:
    path = Path(args.file) if args.file else ec.find_latest()
    if path is None or not path.is_file():
        return _fail("no transcript found; pass a .jsonl transcript file")
    try:
        if args.economics_action == "resume-check":
            res = ec.resume_check(path, max_context=args.max_context, idle_minutes=args.idle_minutes)
            if args.json:
                _dump(args, res)
            else:
                print(("⚠️  " + res["advice"]) if res["warn"] else f"✅ Resuming is cheap enough (context {res['context_tokens']} tokens).")
            return 0
        res = ec.report(path, top=args.top)
    except ec.EconomicsError as exc:
        return _fail(str(exc))
    if args.json:
        _dump(args, res)
        return 0
    print(f"# Cost report for {res['file']}\n")
    print(f"- Turns: {res['turns']} ({res['damaged_lines']} damaged line(s) skipped)")
    print(f"- Cache read ratio: {res['cache_read_ratio']}")
    print(f"- Cost by kind (relative weights): {res['cost_by_kind']}")
    print(f"- Chatter turns (acknowledgements that re-read the context): {res['chatter_turns']}")
    print("\n## By model")
    for name, m in sorted(res["by_model"].items()):
        print(f"- {name}: {m['turns']} turn(s), input {m['input']}, cache write {m['cache_write']}, cache read {m['cache_read']}, output {m['output']}, cost {m['cost']}")
    print("\n## Most costly turns")
    for r in res["top_turns"]:
        print(f"- turn {r['turn']}: cost {r['cost']}, context {r['context_tokens']} tokens, output {r['output']}")
    print(f"\n_{res['note']}_")
    return 0


def _execute(item: Dict[str, Any]) -> Dict[str, Any]:
    try:
        p = subprocess.run(item["argv"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=item.get("max_seconds", 1800))
        return {"exit_code": p.returncode, "output": (p.stdout or "") + (p.stderr or "")}
    except subprocess.TimeoutExpired:
        return {"exit_code": 124, "output": "timed out"}
    except OSError as exc:
        return {"exit_code": 127, "output": str(exc)}


def cmd_queue(args: Any, root: Path) -> int:
    try:
        act = args.queue_action
        if act == "add":
            item = rq.enqueue(root, args.command_args, args.max_seconds, args.name or "")
            print(f"✅ Queued #{item['id']}: {item['name']}")
        elif act == "concurrency":
            rq.set_concurrency(root, args.n)
            print(f"✅ Concurrency is now {args.n}")
        elif act == "run":
            rq.recover(root)
            print(f"✅ Ran {rq.run_pending(root, _execute)} item(s)")
        else:
            rq.recover(root)
            st = rq.status(root)
            if args.json:
                _dump(args, st)
            else:
                c = st["counts"]
                print(f"waiting {c['waiting']}, running {c['running']}, done {c['done']}, failed {c['failed']}; concurrency {st['concurrency']}")
                if st["paused"]:
                    print(f"⏸  Paused until {st['paused_until']}: {st['pause_reason']}")
    except rq.QueueError as exc:
        return _fail(str(exc))
    return 0


def cmd_live_status(args: Any, root: Path) -> int:
    if args.live_action == "record":
        try:
            event = json.loads(sys.stdin.read() or "{}")
        except ValueError:
            event = {}
        ls.record(root, event if isinstance(event, dict) else {})
        return 0
    if getattr(args, "line", False):
        line = ls.status_line(root)
        print(json.dumps({"line": line}) if args.json else line)
        return 0
    res = ls.read(root)
    runs = ls.agent_runs(root)
    if runs:
        res["dispatch"] = runs
    if args.json:
        _dump(args, res)
    else:
        print(f"Agent is {res['state']}")
        active = ls.agent_runs(root)
        for unit, state in sorted(active.get("runs", {}).items()):
            print(f"  {active['story']} {unit}: {state}")
    return 0


def _read_json(path: str) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def cmd_maintainer(args: Any, root: Path) -> int:
    try:
        manifest = mt.load_manifest(root)
        if args.maintainer_action == "validate":
            print(f"✅ Manifest is valid ({len(manifest['repos'])} repo(s))")
            return 0
        state = mt.load_state(root)
        facts = _read_json(args.facts) if args.facts else {}
        findings = _read_json(args.findings) if args.findings else {}
        run_plan = mt.plan(manifest, state, facts, findings)
    except (mt.MaintainerError, OSError, ValueError) as exc:
        return _fail(str(exc))
    pm_out = None
    if getattr(args, "events", None):
        try:
            pm_out = _project_manager_step(args, root, run_plan)
        except (pl.PlanError, pm.ProjectManagerError, OSError, ValueError) as exc:
            return _fail(str(exc))
    if args.json:
        _dump(args, dict(run_plan, project_manager=pm_out) if pm_out else run_plan)
    else:
        print(mt.report(manifest, run_plan, datetime.date.today().isoformat()))
        if pm_out:
            print(pm.digest_markdown(pm_out["digest"]))
    return 0


def _project_manager_step(args: Any, root: Path, run_plan: Dict[str, Any]) -> Dict[str, Any]:
    """DEV-280: reconcile the plan from events as part of the routine. Any open repo breaker or paused queue stops writes."""
    events = _read_json(args.events)
    if "pulls" in events or "runs" in events:
        events = dict(pm.normalize_github(events.get("pulls", []), events.get("runs", [])), commits=events.get("commits", []))
    plan = pl.load(root)
    breaker = any(r.get("breaker_open") for r in run_plan["repos"].values())
    res = pm.run_reconcile(root, plan, events, write=bool(getattr(args, "apply_plan", False)), paused=bool(rq.status(root)["paused"]), breaker_open=breaker)
    today = datetime.date.today()
    rep = pm.digest(res["plan"], today, pm.activity(events), changes=res["changes"], needs_human=pm.pending_cards(root))
    return {"changes": res["changes"], "refused": res["refused"], "written": res["written"], "digest": rep}


def cmd_agent_memory(args: Any, root: Path) -> int:
    try:
        act = args.memory_action
        if act == "write":
            text = args.text if args.text is not None else sys.stdin.read()
            path = am.write_layer(root, args.role, args.layer, text, append=args.append)
            print(f"✅ Wrote {path.relative_to(root)}")
            return 0
        if act == "show":
            print(am.layer_path(root, args.role, args.layer).read_text(encoding="utf-8"), end="")
            return 0
        if act == "apply":
            am.apply_proposal(root, args.role)
            print("✅ Applied the curation proposal")
            return 0
        src = am.layer_path(root, args.role, "memory")
        if not src.is_file():
            return _fail(f"{args.role} has no memory layer yet")
        if act == "curate":
            res = am.write_proposal(root, args.role)
            print(f"Proposal written next to the memory file: {len(res['removed_lines'])} line(s) to remove, {len(res['conflicts'])} conflict(s) need a person.")
            return 0
        problems = am.lint(src.read_text(encoding="utf-8"), f"{args.role} memory", am.MAX_MEMORY_BYTES)
        for p in problems:
            print(f"- {p['kind']}: {p['text']}")
        print("✅ No problems" if not problems else f"⚠️  {len(problems)} problem(s)")
        return 1 if problems else 0
    except (am.MemoryError_, OSError) as exc:
        return _fail(str(exc))
