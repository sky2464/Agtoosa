"""``ship --release|retro``, ``revert``, ``debug`` and ``qa`` (DEV-229, DEV-230, DEV-231)."""

import json
from pathlib import Path
from typing import Any, Callable, Dict

from agtoosa.workflow import debug_qa as dq
from agtoosa.workflow import revert as rv
from agtoosa.workflow import ship_phase as sp


def _out(args: Any, data: Dict[str, Any], text: str) -> None:
    print(json.dumps(data, indent=2) if getattr(args, "json", False) else text)


def _guard(args: Any, fn: Callable[[], int], errors: tuple) -> int:
    try:
        return fn()
    except errors as exc:
        print(json.dumps({"error": str(exc)}) if getattr(args, "json", False) else f"❌ {exc}")
        return 1


def cmd_ship_phase(args: Any, workspace_root: Path) -> int:
    """Called from `ship` when --release, --deploy or the `retro` action is used."""
    def go() -> int:
        if args.story == "retro":
            story = getattr(args, "extra", None)
            if not story:
                raise sp.ShipError("usage: agtoosa ship retro DEV-n")
            res = sp.retro(workspace_root, story)
            _out(args, res, f"📝 Retro written to {res['retro']}\n   {len(res['proposals'])} follow-up(s) proposed as PENDING (nothing was applied)")
            return 0
        story = args.story
        if args.release:
            res = sp.release(workspace_root, story, getattr(args, "release_version", None))
            from agtoosa.workflow import plan_sync
            plan_sync.sync_safely(workspace_root, "ship")
            _out(args, res, f"🚀 {story} shipped: changelog ({res['heading']}), archived to {res['archived_to']}, "
                            f"plan {'updated' if res['plan_updated'] else 'unchanged'}"
                 + "".join(f"\n   ⚠️ {w}" for w in res["warnings"]))
        if getattr(args, "deploy", False):
            import sys
            if not sys.stdin.isatty():
                raise sp.ShipError("deploy needs a person at a terminal")
            res = sp.deploy(workspace_root, story, input(f"Type {story} to run the deploy hook: ").strip())
            _out(args, res, f"deploy hook exited {res['exit_code']}")
            return 0 if res["exit_code"] == 0 else 1
        return 0
    from agtoosa.security.approvals import ApprovalError
    return _guard(args, go, (sp.ShipError, ApprovalError))


def cmd_ship_readiness(args: Any, workspace_root: Path) -> int:
    def go() -> int:
        items = sp.readiness(workspace_root, args.story)
        critical = [i for i in items if i["severity"] == "critical"]
        _out(args, {"story": args.story, "ready": not critical, "items": items},
             "\n".join([("🚫 not ready" if critical else "✅ ready") + f": {args.story}"]
                       + [f"   {'❌' if i['severity'] == 'critical' else '⚠️'} {i['message']}" for i in items]))
        return 1 if critical else 0
    return _guard(args, go, (sp.ShipError,))


def cmd_revert(args: Any, workspace_root: Path) -> int:
    def go() -> int:
        res = rv.revert(workspace_root, args.unit, apply=args.apply)
        lines = [f"{'↩️  Reverted' if res['applied'] else '🔍 Dry run: would revert'} {args.unit} "
                 f"({len(res['commits'])} commit(s), newest first)"]
        lines += [f"   • {c['commit']} {c['subject']}" for c in res["commits"]]
        for i in res["interleaved"]:
            lines.append(f"   ⚠️ later commit {i['commit']} touches {', '.join(i['files'])}; conflicts are possible")
        if not res["applied"]:
            lines.append("   Nothing changed. Add --apply to create revert commits.")
        _out(args, res, "\n".join(lines))
        return 0
    return _guard(args, go, (rv.RevertError,))


def cmd_debug(args: Any, workspace_root: Path) -> int:
    def go() -> int:
        a = args.debug_action
        if a == "start":
            res = dq.start(workspace_root, args.name, args.mode, args.problem or "")
        elif a == "phase":
            res = dq.phase(workspace_root, args.name, args.phase, args.notes)
        elif a == "repro":
            res = dq.repro(workspace_root, args.name, args.command)
        elif a == "link-test":
            res = dq.link_test(workspace_root, args.name, args.test_id)
        elif a == "instrument":
            res = dq.instrument(workspace_root, args.name, args.note)
        else:
            res = dq.status(dq._load(workspace_root, args.name))
        _out(args, res, f"{'✅' if res['complete'] else '🔧'} {res['slug']} ({res['mode']}): "
                        + ("complete" if res["complete"] else "still needs " + ", ".join(res["missing"])))
        return 0
    return _guard(args, go, (dq.DebugQAError,))


def cmd_qa(args: Any, workspace_root: Path) -> int:
    def go() -> int:
        a = args.qa_action
        if a == "plan":
            mapping: Dict[str, list] = {}
            for item in args.map or []:
                ac, _, test = item.partition("=")
                mapping.setdefault(ac, []).append(test)
            res = dq.plan(workspace_root, args.story, mapping, args.smoke)
            text = "\n".join([f"🗺️  QA plan for {args.story}"] + [
                f"   {ac} [{r['category']}{', smoke' if r['smoke'] else ''}]: " + (", ".join(r["tests"]) or "NO TESTS")
                for ac, r in res["acs"].items()] + ([f"   ⚠️ uncovered: {', '.join(res['uncovered'])}"] if res["uncovered"] else []))
            _out(args, res, text)
            return 0
        if a == "run":
            res = dq.run(workspace_root, args.story, smoke_only=args.smoke)
            text = "\n".join([f"🧪 QA run for {args.story}: {res['coverage']}"] + [
                f"   {'✅' if r['state'] == 'passed' else '❌' if r['state'] == 'failed' else '⬜'} {ac} {r['state']}"
                for ac, r in res["results"].items()] + [f"   🐞 defect captured as {d}" for d in res["defects"]])
            _out(args, res, text)
            return 0 if not res["uncovered"] and res["counts"]["failed"] == 0 else 1
        from agtoosa.cli.graph_cmd import get_default_db_path
        from agtoosa.graph.store import GraphStore
        db = get_default_db_path(workspace_root)
        if not db.exists():
            raise dq.DebugQAError("knowledge graph not found; run 'agtoosa graph build'")
        files = args.files
        if not files:
            from agtoosa.core.lifecycle import LifecycleEngine
            files = LifecycleEngine(GraphStore(db), workspace_root).get_git_modified_files()
        res = dq.select_regression(GraphStore(db), workspace_root, files)
        _out(args, res, f"🎯 {len(res['tests'])} regression test(s) in the blast radius of {len(files)} changed file(s):\n"
                        + "\n".join(f"   {t}" for t in res["tests"]))
        return 0
    return _guard(args, go, (dq.DebugQAError,))
