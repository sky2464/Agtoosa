"""Operations commands: economics, queue, live-status, maintainer, agent-memory (DEV-248 to DEV-252, DEV-338).

All local, except ``maintainer labels|surface-audit|branches``, which reach GitHub through ``gh``.
"""

import datetime
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

from agtoosa.workflow import agent_memory as am
from agtoosa.workflow import command_log
from agtoosa.workflow import economics as ec
from agtoosa.workflow import live_status as ls
from agtoosa.workflow import maintainer as mt
from agtoosa.workflow import planning as pl
from agtoosa.workflow import project_manager as pm
from agtoosa.workflow import repo_upkeep as ru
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


def _execute(item: Dict[str, Any], root: Path | None = None) -> Dict[str, Any]:
    try:
        p = subprocess.run(item["argv"], cwd=root, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=item.get("max_seconds", 1800))
        return {"exit_code": p.returncode, "output": (p.stdout or "") + (p.stderr or "")}
    except subprocess.TimeoutExpired:
        return {"exit_code": 124, "output": "timed out"}
    except OSError as exc:
        return {"exit_code": 127, "output": str(exc)}


def cmd_queue(args: Any, root: Path) -> int:
    try:
        act = args.queue_action
        if not root.is_dir():
            raise rq.QueueError(f"not a workspace directory: {root}")
        if act == "add":
            item = rq.enqueue(root, args.command_args, args.max_seconds, args.name or "")
            print(f"✅ Queued #{item['id']}: {item['name']}")
        elif act == "concurrency":
            rq.set_concurrency(root, args.n)
            print(f"✅ Concurrency is now {args.n}")
        elif act == "run":
            rq.recover(root)
            summary = rq.drain(root, lambda item: _execute(item, root))
            if args.json:
                _dump(args, summary)
            else:
                print(f"Ran {summary['ran']} item(s) in {summary['attempts']} attempt(s): "
                      f"done {summary['done']}, failed {summary['failed']}, waiting {summary['waiting']}")
                if summary["paused"]:
                    print(f"Paused until {summary['paused_until']}")
            return 1 if summary["failed"] else 0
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


def _gh_call(argv: List[str], text: str) -> Tuple[int, str]:
    try:
        res = subprocess.run(argv, input=text, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=120)
    except FileNotFoundError as exc:
        raise ru.UpkeepError("this needs the GitHub command line tool `gh` (https://cli.github.com)") from exc
    except subprocess.TimeoutExpired as exc:
        raise ru.UpkeepError("GitHub did not answer within 120 seconds") from exc
    return res.returncode, res.stdout


def _labels_text(res: Dict[str, Any]) -> List[str]:
    lines = [f"➕ {label['name']} (#{label['color']})" for label in res["create"]]
    lines += [f"✏️  {label['name']}: {', '.join(label['changed'])}" for label in res["update"]]
    if not lines:
        lines.append("✅ Every label in docs/github-labels.json is up to date")
    elif res["applied"]:
        lines.append(f"✅ Wrote {len(res['written'])} label(s)")
    else:
        lines.append("Dry run. Nothing changed; pass --apply to create and update these labels.")
    if res["kept"]:
        lines.append(f"{len(res['kept'])} other label(s) on GitHub are left alone.")
    return lines


def _surface_text(res: Dict[str, Any]) -> List[str]:
    if not res["drift"]:
        return [f"✅ {res['repo']} matches docs/github-surface-manifest.json"]
    lines = [f"❌ {d['setting']}: missing {', '.join(d['wanted'])}" if d["setting"] == "topics"
             else f"❌ {d['setting']}: should be {json.dumps(d['wanted'], ensure_ascii=False)}, is {json.dumps(d['found'], ensure_ascii=False)}"
             for d in res["drift"]]
    return lines + ["Nothing was changed. Fix the repository settings, or the file if the change was meant."]


def _branches_text(res: Dict[str, Any]) -> List[str]:
    lines = [f"🗑  {b['name']} (merged in #{b['pull']} on {str(b['merged_at'])[:10]})" for b in res["delete"]]
    lines += [f"   kept {b['name']}: {b['reason']}" for b in res["kept"]]
    if not res["delete"]:
        lines.append(f"✅ No merged branch is older than {res['days']} days")
    elif res["applied"]:
        lines.append(f"✅ Deleted {len(res['deleted'])} branch(es) on GitHub")
    else:
        lines.append(f"Dry run. Nothing changed; pass --apply to delete {len(res['delete'])} branch(es) on GitHub.")
    return lines


def _repo_upkeep(args: Any, root: Path) -> int:
    """Labels, settings and branches on GitHub. Only ``--apply`` writes, and the settings check never does."""
    act = args.maintainer_action
    try:
        if args.apply and act == "surface-audit":
            raise ru.UpkeepError("surface-audit only compares; it has nothing to apply")
        repo = ru.repo_name(args.repo or "", _gh_call)
        if act == "labels":
            res = ru.labels_run(root, repo, _gh_call, write=args.apply)
            lines = _labels_text(res)
        elif act == "surface-audit":
            res = ru.surface_run(root, repo, _gh_call)
            lines = _surface_text(res)
        else:
            res = ru.branches_run(repo, _gh_call, days=args.days, write=args.apply)
            lines = _branches_text(res)
    except ru.UpkeepError as exc:
        if args.json:
            _dump(args, {"error": str(exc)})
            return 3
        return _fail(str(exc))
    if args.json:
        _dump(args, res)
    else:
        print("\n".join(lines))
    return 1 if res.get("drift") else 0


def cmd_maintainer(args: Any, root: Path) -> int:
    act = args.maintainer_action
    if act == "readiness":
        from agtoosa.cli.phase_cmds import cmd_ship_readiness
        args.story = "all"
        return cmd_ship_readiness(args, root)
    if act in ("labels", "surface-audit", "branches"):
        options = {"repo": args.repo, "days": args.days, "apply": args.apply}
        return command_log.run_noted(root, f"maintainer {act}", "", options, lambda: _repo_upkeep(args, root))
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
