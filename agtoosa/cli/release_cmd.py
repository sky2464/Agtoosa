"""``agtoosa release`` and ``agtoosa ship <version>``: tie the Master-Plan to versions (DEV-343)."""

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import release_plan as rp
from agtoosa.workflow.release_plan import ReleaseError

FAILURES = (ReleaseError, OSError, ValueError)


def add_versioning_args(parser: Any, first: bool = True) -> None:
    if first:
        parser.add_argument("--first-version", type=str, help="The version to work towards first, e.g. 0.1.0 or 1.0.0-alpha")
    parser.add_argument("--stages", type=str, help="Test stages before a final release, e.g. alpha,beta,rc or none")
    parser.add_argument("--before-one", choices=["patch", "minor"], help="Before 1.0, which number a feature raises: patch (0.0.x) or minor (0.x.0)")


def _stages(raw: Any) -> Any:
    return None if raw is None else [s for s in str(raw).replace(" ", ",").split(",") if s]


def _said(rule: Dict[str, Any]) -> str:
    raises = "the last number" if rule["before_one"] == "patch" else "the middle number"
    return (f"First version {rule['first']}; stages: {', '.join(rule['stages']) or 'none'}; before 1.0 a feature raises {raises}")


def onboard_versions(args: Any, root: Path, interactive: bool) -> Dict[str, Any]:
    """Set the versioning rule from flags or answers. Without either, say what to ask the person."""
    first, stages, before = args.first_version, _stages(args.stages), args.before_one
    rule = rp.rule(root)
    given = bool(first or before) or stages is not None
    if rule and not given:
        return {"set": True, "rule": rule, "note": f"{_said(rule)} (kept)"}
    tip = rp.suggest_rule(root)
    if interactive and not given:
        now = f" (released now: {tip['current']})" if tip["current"] else ""
        try:
            first = input(f"Which version comes first?{now} [{tip['first']}, or 'skip']\n> ").strip() or tip["first"]
            if first.lower() != "skip":
                stages = _stages(input("Test stages before a final release? [alpha,beta,rc, or 'none']\n> ").strip() or "alpha,beta,rc")
                given = True
        except EOFError:
            given = False
    if not given:
        return {"set": False, "suggested": tip,
                "note": f"not chosen yet. Ask the person, then run: agtoosa release rule --first {tip['first']}"}
    chosen = rp.choose_rule(root, first or "", stages, before or "")
    return {"set": True, "rule": chosen, "note": _said(chosen)}


def _show(view: Dict[str, Any]) -> str:
    if view["rule"] is None:
        tip = view["suggested"]
        released = f"Released now: {tip['current']}. " if tip["current"] else ""
        return (f"{released}No versioning rule yet. Ask the person which version comes first, then run:\n"
                f"  agtoosa release rule --first {tip['first']} --stages alpha,beta,rc --before-one {tip['before_one']}")
    lines = [f"Released: {view['current'] or 'nothing yet'}"]
    for version in view["versions"]:
        done = sum(1 for s in version["stories"] if s["done"])
        lines += ["", f"{version['version']} (planned): {done} of {len(version['stories'])} stories done"]
        lines += [f"  {'✅' if s['done'] else '•'} {s['id']} {s['title']} [{s['change']}, {s['tasks_done']}/{s['tasks']} tasks]" for s in version["stories"]]
    if view["problems"]:
        lines += ["", "To fix:"] + [f"  ⚠️ {p['item']}. Fix: {p['fix']}" for p in view["problems"]]
    tip = view["proposal"]
    because = f" because {'; '.join(tip['because'])}" if tip["because"] else ""
    lines += ["", f"By the rule, the next version is {tip['version']} ({tip['step']} step){because}."]
    return "\n".join(lines)


def cmd_release(args: Any, root: Path) -> int:
    action = args.release_action
    try:
        if action == "show":
            result = rp.roadmap(root)
            text = _show(result)
        elif action == "rule":
            result = rp.choose_rule(root, args.first or args.release_target or "", _stages(args.stages), args.before_one or "")
            text = f"✅ {_said(result)}\n   Written to docs/constitution.md; planned: {', '.join(result['planned']) or 'nothing'}"
        elif not args.release_target:
            raise ReleaseError(f"usage: agtoosa release {action} <version>")
        elif action == "drop":
            result = rp.remove(root, args.release_target)
            text = f"✅ {result['version']} is no longer planned"
        else:
            result = rp.add(root, args.release_target, args.stories, args.step or "", args.stage or "")
            moved = f" with {', '.join(result['stories'])}" if result["stories"] else ""
            text = f"✅ {result['version']} is planned{moved}"
    except FAILURES as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    print(json.dumps(result, indent=2) if args.json else text)
    return 0


def _items(items: List[Dict[str, str]]) -> List[str]:
    return [f"   {'❌' if i['severity'] == 'critical' else '⚠️'} {i['message']}" for i in items]


def cmd_ship_version(args: Any, root: Path) -> int:
    """Check a whole version (``--readiness``) or close it: changelog and plan. It never tags or publishes."""
    try:
        if args.deploy:
            raise ReleaseError("--deploy works with one story, not with a version")
        items = rp.readiness(root, args.story)
        blocked = any(i["severity"] == "critical" for i in items)
        if args.readiness or blocked:
            head = f"🚫 {args.story} is not ready" if blocked else f"✅ {args.story} is ready"
            print(json.dumps({"version": args.story, "ready": not blocked, "items": items}, indent=2) if args.json
                  else "\n".join([head] + _items(items)))
            return 1 if blocked else 0
        result = rp.close_version(root, args.story)
    except FAILURES as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    lines = [f"🚀 {result['version']} is closed: CHANGELOG.md is dated {result['date']} and the Master-Plan says released",
             *[f"   ⚠️ {w}" for w in result["warnings"]],
             f"   Nothing is tagged or published yet. Once this is merged and CI on that commit is green, run: {result['tag']}"]
    print(json.dumps(result, indent=2) if args.json else "\n".join(lines))
    return 0


def cmd_merge_driver(args: Any, root: Path) -> int:
    """``agtoosa merge-driver install|run`` (DEV-353)."""
    from agtoosa.workflow import plan_merge as pm
    if args.md_action == "run":
        if len(args.md_files) < 3:
            print("❌ merge-driver run needs the base, current and other file (git passes %O %A %B %P)")
            return 2
        base, current, other = (Path(f) for f in args.md_files[:3])
        path = args.md_files[3] if len(args.md_files) > 3 else ""
        try:
            return pm.run_driver(base, current, other, path)
        except (OSError, RuntimeError) as exc:
            print(f"❌ merge-driver: {exc}")
            return 2
    try:
        done = pm.install(root)
    except (OSError, ValueError) as exc:
        print(f"❌ merge-driver install: {exc}")
        return 1
    except subprocess.CalledProcessError as exc:  # not a git repository
        print(f"❌ merge-driver install needs a git repository: {exc}")
        return 1
    if getattr(args, "json", False):
        print(json.dumps(done, indent=2))
        return 0
    print("✅ CHANGELOG.md, docs/Master-Plan.md and docs/plan/plan.json now merge by story: both sides' entries and rows are kept")
    print("   .gitattributes: " + ("added " + ", ".join(done["added"]) if done["added"] else "already set"))
    print("   git config merge.agtoosa-plan.driver set for this clone")
    return 0
