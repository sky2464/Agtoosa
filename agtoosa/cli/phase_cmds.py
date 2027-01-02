"""``ship --release|retro``, ``revert``, ``debug``, ``qa`` and ``review --cross-model`` (DEV-229 to DEV-231, DEV-334)."""

import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict

from agtoosa.workflow import command_log
from agtoosa.workflow import cross_review as xr
from agtoosa.workflow import debug_qa as dq
from agtoosa.workflow import launch_readiness as lr
from agtoosa.workflow import revert as rv
from agtoosa.workflow import ship_followup as sf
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
            if not sys.stdin.isatty():
                raise sp.ShipError("deploy needs a person at a terminal")
            res = sp.deploy(workspace_root, story, input(f"Type {story} to run the deploy hook: ").strip())
            _out(args, res, f"deploy hook exited {res['exit_code']}")
            return 0 if res["exit_code"] == 0 else 1
        return 0
    from agtoosa.security.approvals import ApprovalError
    return _guard(args, go, (sp.ShipError, ApprovalError))


def _launch_readiness(args: Any, root: Path) -> int:
    report = lr.launch_report(root)
    lines = ["✅ ready to launch" if report["ready"] else "🚫 not ready to launch"]
    for check in report["checks"]:
        mark = "✅" if check["ok"] else "❌" if check["need"] == lr.MUST else "⚠️"
        lines.append(f"   {mark} {check['message']}" + (f". Fix: {check['fix']}" if check["fix"] else ""))
    _out(args, report, "\n".join(lines))
    return 0 if report["ready"] else 1


def cmd_cross_review(args: Any, workspace_root: Path) -> int:
    """``review --cross-model``: print the prompt, or record the reply with ``--result``. Never a verdict."""
    def go() -> int:
        try:
            if args.strict or args.junit or args.out_format != "text":
                raise xr.CrossReviewError("--cross-model gives no verdict, so it does not go with --strict, --junit or --format")
            if args.result:
                res = xr.record_answer(workspace_root, Path(args.result), args.diff or "", args.story or "")
                _out(args, res, f"📝 Review recorded in {res['ledger']}. It is stored as untrusted text and changes no verdict."
                     + (f"\n   ⚠️ It contains phrases aimed at an AI: {', '.join(res['signals'])}" if res["signals"] else ""))
                return 0
            res = xr.build_prompt(workspace_root, args.diff or "", args.story or "")
        except xr.CrossReviewError as exc:
            print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}", file=sys.stdout if args.json else sys.stderr)
            return 3
        _out(args, res, res["prompt"])
        if not args.json:
            print(f"ℹ️  Nothing was sent. Give this prompt to a second model ({len(res['files'])} file(s), secrets redacted; check it "
                  "first), save its reply, then run: agtoosa review --cross-model --result <file>", file=sys.stderr)
        return 0
    return command_log.run_noted(workspace_root, "review --cross-model", args.story or "",
                                 {"diff": args.diff, "result": bool(args.result)}, go)


def cmd_ship_readiness(args: Any, workspace_root: Path) -> int:
    if args.story.lower() == "all":
        return command_log.run_noted(workspace_root, "ship all --readiness", "all", {}, lambda: _launch_readiness(args, workspace_root))

    def go() -> int:
        items = sp.readiness(workspace_root, args.story)
        critical = [i for i in items if i["severity"] == "critical"]
        _out(args, {"story": args.story, "ready": not critical, "items": items},
             "\n".join([("🚫 not ready" if critical else "✅ ready") + f": {args.story}"]
                       + [f"   {'❌' if i['severity'] == 'critical' else '⚠️'} {i['message']}" for i in items]))
        return 1 if critical else 0
    return _guard(args, go, (sp.ShipError,))


def cmd_ship_follow_up(args: Any, workspace_root: Path) -> int:
    """What failed or is unfinished after shipping. Reads once and exits 0, also when GitHub cannot be asked."""
    facts = sf.follow_up(workspace_root)
    _out(args, facts, sf.follow_up_text(facts))
    return 0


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


def cmd_request_step(args: Any, workspace_root: Path) -> int:
    """``next step "<request>"``: the next bounded action for the host (DEV-412).

    The only thing written is the local checkpoint, so that "continue" works in another session (DEV-416)."""
    from agtoosa.workflow import autopilot, intent, request_checkpoint, request_flow
    request = " ".join(args.words)
    if getattr(args, "release_facts", None):  # read-only: whether the tag may be pushed, from what the host saw (DEV-415)
        from agtoosa.workflow import ship_phase
        try:
            facts = json.loads(Path(args.release_facts).read_text(encoding="utf-8"))
            decision = ship_phase.release_decision(facts if isinstance(facts, dict) else {})
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            decision = {"outcome": "blocked", "push": False, "reasons": [f"the release facts cannot be read: {type(exc).__name__}"]}
        _out(args, decision, f"➡️  {decision['outcome']}" + "".join(f"\n   {r}" for r in decision["reasons"]))
        return 1 if decision["outcome"] == "blocked" else 0
    if intent.classify(request).kind == "resume":
        step = request_flow.resume(workspace_root, request, authorized=args.authorized)
    else:
        step = request_flow.next_step(
            workspace_root, request, story=args.story or "", files=args.file, needs=args.need,
            authorized=args.authorized, edited=args.edited, verification=args.verification or "", attempts=args.attempts,
            reconciled=args.reconciled)
        if autopilot.mode(workspace_root) is not None:
            if step.action == "save":
                step = request_flow.save_idea(workspace_root, request)
            elif step.action in request_checkpoint.NEXT:
                request_checkpoint.save(workspace_root, step.action, task=args.story or "")
            elif step.action == "done":
                (workspace_root / request_checkpoint.PATH).unlink(missing_ok=True)
    _out(args, step.to_dict(), f"➡️  {step.action}: {step.reason}" + (f"\n   {step.question}" if step.question else ""))
    return 0
