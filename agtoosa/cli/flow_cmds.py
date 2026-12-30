"""checkpoint, hello, budget, roles and workspace commands (DEV-180, 181, 182, 188, 261)."""

import json
import sys
from pathlib import Path
from typing import Any

from agtoosa.security import approvals
from agtoosa.workflow import adapters as ad
from agtoosa.workflow import checkpoints as cp
from agtoosa.workflow import command_log
from agtoosa.workflow import dogfood as dg
from agtoosa.workflow import lean_budget as lb
from agtoosa.workflow import roles as rl
from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import start as st
from agtoosa.workflow import workspace as ws

ERRORS = (cp.CheckpointError, rl.RoleError, ws.WorkspaceError, sa.SpecError, dg.TrackError, approvals.ApprovalError, ad.AdapterError, OSError, ValueError)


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


def _home(args: Any) -> Path:
    return Path(args.home) if getattr(args, "home", None) else Path.home()


@guarded
def cmd_checkpoint(args: Any, root: Path) -> int:
    if args.checkpoint_action == "confirm":
        if not args.phase:
            return _fail("name the phase to confirm, for example: checkpoint confirm DEV-001 1")
        rec = cp.confirm(root, args.story, args.phase, args.verifier)
        print(f"✅ Phase {args.phase} confirmed by {rec['verifier']} at {rec['commit'][:8]}")
        return 0
    items = cp.status(root, args.story)
    for p in items:
        mark = {"confirmed": "✅", "unconfirmed": "⏸ ", "invalidated": "⚠️ "}[p["state"]]
        print(f"{mark} Phase {p['phase']} {p['name']}: {p['state']}")
        if p["state"] != "confirmed":
            print(f"     Try: {p['steps']}\n     Expect: {p['expect'] or '(not stated)'}\n     Then: agtoosa checkpoint confirm {args.story} {p['phase']}")
    if not items:
        print("No checkpoints in this spec.")
    return 1 if any(p["state"] != "confirmed" for p in items) else 0


@guarded
def cmd_hello(args: Any, root: Path) -> int:
    res = st.hello(root, _home(args), args.pick)
    print(res["greeting"])
    if res.get("question"):
        print(res["question"])
        print("  " + ", ".join(res["projects"]))
    for s in res["next_steps"]:
        print(f"→ {s}")
    return 0


@guarded
def cmd_budget(args: Any, root: Path) -> int:
    res = lb.first_start(root) if args.budget_action == "first-start" else lb.slice_context(root, args.story or "")
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        print(res["text"])
        print(f"~{res['tokens']} tokens of a {res['budget']} budget")
    return 0


def _show_specialists(args: Any) -> int:
    lanes = rl.specialists()
    if args.json:
        print(json.dumps({"specialists": lanes}, indent=2))
        return 0
    for kind, heading in (("job", "One per job:"), ("review", "One per point of view, for a review:")):
        print(heading)
        for lane in (s for s in lanes if s["kind"] == kind):
            print(f"  {lane['specialist']:12} {lane['purpose']}{'' if lane['edits'] else ' Read-only.'}")
            print(f"  {'':12} {', '.join(lane['commands'])}")
    return 0


@guarded
def cmd_roles(args: Any, root: Path) -> int:
    if args.roles_action == "specialists":
        return command_log.run_noted(root, "roles specialists", "", {}, lambda: _show_specialists(args))
    if args.json:
        print(json.dumps(rl.route(root, args.job) if args.roles_action == "route" and args.job else rl.table(root), indent=2))
        return 0
    if args.roles_action == "route":
        if not args.job:
            return _fail("give a job, for example: roles route review")
        r = rl.route(root, args.job)
        print(f"{r['job']} → {r['role']} ({r['tier']}" + (f", model {r['model']}" if r["model"] else ", no model configured for this tier") + ")" + (" [fallback]" if r["fallback"] else ""))
        return 0
    for r in rl.table(root):
        print(f"{r['role']:9} {r['tier']:9} {r['model'] or '-':20} {', '.join(r['jobs'])}")
    return 0


@guarded
def cmd_workspace(args: Any, root: Path) -> int:
    home, act = _home(args), args.workspace_action
    if act == "adopt":
        print(f"✅ Adopted {ws.adopt(home, Path(args.target or '.'), args.name or '')}")
    elif act == "list":
        for n, p in st.projects(home).items():
            print(f"{n}: {p}")
    elif act == "status":
        for s in ws.statuses(home):
            print(f"{s['project']}: {'ok' if s['exists'] else 'MISSING'}, state {'yes' if s['has_state'] else 'no'}, adapters {', '.join(s['adapter_files']) or 'none'}")
    else:
        for p in ws.propagate(home, args.apply):
            print(f"{p['project']}: {p['action']}" + (f" {', '.join(p['platforms'])}" if p["action"] == "update" else f" ({p['reason']})"))
        if not args.apply:
            print("Dry run. Pass --apply to refresh the files.")
    return 0


@guarded
def cmd_track(args: Any, root: Path) -> int:
    if args.track_value:
        dg.set_track(root, args.track_value)
    state = dg.current(root)
    if args.request:
        picked = dg.request_track(root, " ".join(args.request))
        if picked != state["track"]:
            state["source"] = "words in the request"
        state["track"] = picked
    info = dg.guidance(state["track"])
    if args.json:
        print(json.dumps({**state, **info}, indent=2))
        return 0
    print(f"Track: {state['track']} ({state['source']})")
    print(info["what"])
    for stage in ("plan", "build", "ship", "status"):
        for line in info[stage]:
            print(f"  {stage}: {line}")
    return 0
