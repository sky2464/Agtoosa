"""``deps``, ``structure`` and ``compliance`` commands (DEV-206, DEV-207, DEV-208)."""

import json
from pathlib import Path
from typing import Any

from agtoosa.cli import output as out
from agtoosa.core.findings import RunResult, Unexamined
from agtoosa.workflow import compliance as cp
from agtoosa.workflow import constitution as cn
from agtoosa.workflow import deps as dp
from agtoosa.workflow import skill_router as sk
from agtoosa.workflow import structure_rules as sr

DEPS_RULES = {"AGT-DEPS-VULN": "Dependency has a known advisory", "AGT-DEPS-STALE": "Dependency is behind the latest major version",
              "AGT-DEPS-UNPINNED": "Dependency is not pinned, so advisories cannot be matched",
              "AGT-DEPS-MANIFEST": "A dependency manifest could not be parsed"}


def cmd_deps(args: Any, root: Path) -> int:
    res = dp.check(root, offline=args.offline, max_major_behind=args.max_major_behind)
    result = RunResult("deps", findings=res["findings"], rules=dict(DEPS_RULES), strict=args.strict)
    result.receipt.requested = res["dependencies"]
    result.receipt.analyzed = res["checked"]
    result.receipt.unexamined += [Unexamined(f"{u['item']}: {u['reason']}", "not_indexed", True) for u in res["unexamined"]]
    if args.out_format == "text":
        args.out_format = "markdown"
    return out.emit(args, result)


def cmd_structure(args: Any, root: Path) -> int:
    if args.structure_action == "init":
        path = root / sr.CONFIG
        if path.exists():
            return out.tool_error(args, "structure", f"{sr.CONFIG} already exists; not overwriting")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(sr.DEFAULT_TEXT, encoding="utf-8")
        print(f"✅ Wrote {sr.CONFIG}")
        return 0
    try:
        res = sr.run(root)
    except sr.StructureError as exc:
        return out.tool_error(args, "structure", str(exc))
    result = RunResult("structure", findings=res["findings"], rules=dict(sr.RULE_IDS), strict=args.strict)
    result.receipt.requested = res["examined"] + len(res["unexamined"])
    result.receipt.analyzed = res["examined"]
    result.receipt.unexamined += [Unexamined(u, "parse_failure", True) for u in res["unexamined"]]
    if not res["configured"]:
        return out.tool_error(args, "structure", f"no rules configured; run 'agtoosa structure init' to create {sr.CONFIG}")
    if args.out_format == "text":
        args.out_format = "markdown"
    return out.emit(args, result)


def cmd_compliance(args: Any, root: Path) -> int:
    report = cp.run_stages(root, args.stage or None, offline=not args.online, strict=args.strict)
    result = report["result"]
    if args.out_format == "text":
        text = cp.markdown(report)
        if getattr(args, "out_file", None):
            Path(args.out_file).write_text(text, encoding="utf-8")
        else:
            print(text)
        return result.exit_code
    return out.emit(args, result)


def cmd_constitution(args: Any, root: Path) -> int:
    try:
        if args.constitution_action == "init":
            print(f"✅ Wrote {cn.init(root).relative_to(root)}")
            return 0
        if args.constitution_action == "amend":
            res = cn.amend(root, " ".join(args.note or []))
            print(f"✅ Constitution is now version {res['version']}")
            return 0
        res = cn.check(root, args.story or "")
    except cn.ConstitutionError as exc:
        return out.tool_error(args, "constitution", str(exc))
    if not res["present"]:
        return out.tool_error(args, "constitution", f"{cn.PATH} does not exist; run 'agtoosa constitution init'")
    result = RunResult("constitution", findings=res["findings"], rules=dict(cn.RULE_IDS), strict=args.strict)
    result.receipt.requested = len(res["principles"])
    checkable = [p for p in res["principles"] if p["check"]]
    result.receipt.analyzed = len(checkable)
    result.receipt.unexamined += [Unexamined(f"{pid}: advisory, not machine-checkable", "gate_skipped", False) for pid in res["advisory"]]
    if args.out_format == "text":
        args.out_format = "markdown"
    return out.emit(args, result)


def cmd_skill_route(args: Any, root: Path) -> int:
    try:
        if args.skill_action == "check":
            problems = sk.check(root)
            if args.json:
                print(json.dumps({"problems": problems}, indent=2))
            else:
                print("\n".join(f"{'❌' if p['level'] == 'error' else '⚠️ '} {p['message']}" for p in problems) or "✅ Skill catalog is consistent")
            return 1 if any(p["level"] == "error" for p in problems) else 0
        res = sk.route(root, " ".join(args.request))
    except sk.RouterError as exc:
        print(f"❌ {exc}")
        return 1
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"➡️  {res['skill']} ({res['via']}). {res['why']}" + (f"\n   {res['note']}" if res["note"] else ""))
        found = res["intent"]
        print(f"   Reads as {found['kind']}; allows {', '.join(found['effects'])}. {found['question']}".rstrip())
        if res["install"]:
            print(f"   /{res['skill']} is not installed here. Add the advanced commands: {res['install']}")
        for c in res["candidates"]:
            print(f"   - {c['skill']} priority {c['priority']} matched {', '.join(c['matched'])}")
    return 0


def cmd_test_scope(args: Any, root: Path) -> int:
    from agtoosa.workflow import testing_scope as ts
    res = ts.decide(root, args.files or None, ask=args.ask, skip=args.skip, base_ref=args.base_ref)
    if not args.json:
        run = res["run"] if len(res["run"]) < 2000 else f"{len(res['tests'])} tests; list them with --json"
        print(f"Tests: {res['verdict']}. {res['reason']}" + (f"\n  {run}" if run else ""), flush=True)
    code = 0
    if args.run and res["verdict"] == "unknown":
        code = 2
    elif args.run and res["tests"]:
        res["result"] = ts.run_tests(root, res["tests"], quiet=args.json)
        code = res["result"]["exit_code"]
        if not args.json and not res["result"]["ran"]:
            print("✅ These tests already passed on exactly this code. Nothing was run.")
    if args.json:
        print(json.dumps(res, indent=2))
    return code


def cmd_maintenance(args: Any, root: Path) -> int:
    from agtoosa.security import maintenance as mt
    try:
        if args.maintenance_action == "on":
            res = mt.open_window(root, args.minutes, " ".join(args.reason or []))
            print(f"🔓 Framework files are editable until {res['until']}")
        elif args.maintenance_action == "off":
            mt.close_window(root)
            print("🔒 Framework files are protected again")
        else:
            res = mt.status(root)
            print(json.dumps(res, indent=2) if args.json else
                  (f"🔓 open until {res['until']} ({res['reason']})" if res["open"] else "🔒 closed: framework files are protected"))
    except mt.MaintenanceError as exc:
        print(f"❌ {exc}")
        return 1
    return 0


def cmd_undo(args: Any, root: Path) -> int:
    from agtoosa.core import safe_write as sw
    try:
        if args.undo_action == "list":
            items = sw.entries(root)
            print(json.dumps(items, indent=2) if args.json else
                  "\n".join(f"{e['id']}  {e['label']}: {e['path']}" for e in items) or "Nothing to undo.")
            return 0
        res = sw.undo(root, args.id, force=args.force)
        print(f"↩️  {res['action']} {res['path']} ({res['id']})")
    except sw.SafeWriteError as exc:
        print(f"❌ {exc}")
        return 1
    return 0


def _policy_sha(root: Path) -> str:
    import hashlib
    p = root / ".agtoosa" / "policy.yml"
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else ""


def refuse_fork_repair(args: Any) -> bool:
    """In CI, repair on a fork (or an undeterminable) PR needs a maintainer's approval."""
    import os
    from agtoosa.core import untrusted as ut
    event = os.environ.get("GITHUB_EVENT_PATH")
    if not event or getattr(args, "maintainer_approved", False):
        return False
    if ut.is_fork(event_path=Path(event)) is False:
        return False
    print("🚫 This pull request is from a fork (or its origin could not be determined). Repair does not run on it "
          "unless a maintainer re-runs with --maintainer-approved.")
    return True


def cmd_ci_guard(args: Any, root: Path) -> int:
    import os
    from agtoosa.core import untrusted as ut
    try:
        if args.guard_action == "fork":
            event = args.event or os.environ.get("GITHUB_EVENT_PATH")
            fork = ut.is_fork(event_path=Path(event)) if event else None
            if fork is not False:
                ut.require_fork_safe(os.environ, fork)
            state = {"fork": fork, "treat_as_untrusted": fork is not False}
            print(json.dumps(state) if args.json else
                  ("✅ same-repository pull request" if fork is False else "⚠️ fork or unknown origin: analysis ran with no credentials"))
            return 0
        if args.guard_action == "record":
            rec = {"head_sha": args.head, "base_sha": args.base, "policy_sha": _policy_sha(root)}
            if not args.head or not args.base:
                raise ut.UntrustedError("--head and --base are required")
            text = json.dumps(rec, indent=2) + "\n"
            Path(args.output).write_text(text, encoding="utf-8") if args.output else print(text)
            return 0
        recorded = json.loads(Path(args.recorded).read_text(encoding="utf-8"))
        ut.validate_publish(recorded, {"head_sha": args.head, "base_sha": args.base, "policy_sha": _policy_sha(root)})
        print("✅ head, base and policy unchanged since analysis; safe to publish")
        return 0
    except (ut.UntrustedError, OSError, ValueError, TypeError) as exc:
        print(f"🚫 {exc}")
        return 1


def cmd_sbom(args: Any, root: Path) -> int:
    from agtoosa.workflow import sbom as sb
    doc = sb.build(root, version=args.version or "")
    errors = sb.validate(doc)
    if errors:
        print("🚫 generated SBOM is invalid: " + "; ".join(errors))
        return 1
    text = json.dumps(doc, indent=2, sort_keys=True) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"✅ CycloneDX SBOM with {len(doc['components'])} component(s) written to {args.output}")
    else:
        print(text, end="")
    return 0


def cmd_redact(args: Any, root: Path) -> int:
    import sys
    from agtoosa.core import pii
    from agtoosa.core.security import redact_secrets
    text = sys.stdin.read() if args.file in (None, "-") else Path(args.file).read_text(encoding="utf-8", errors="replace")
    out, counts = pii.redact_pii(redact_secrets(text), args.kind or None)
    if args.output:
        Path(args.output).write_text(out, encoding="utf-8")
        print(json.dumps({"redacted": counts}) if args.json else f"✅ wrote {args.output}; redacted {sum(counts.values())} PII item(s)")
    else:
        print(out, end="")
    return 0
