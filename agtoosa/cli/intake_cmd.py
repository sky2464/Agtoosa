"""``agtoosa init``, ``goal`` and ``status readiness`` (DEV-226)."""

import json
import sys
from pathlib import Path
from typing import Any, Optional

from agtoosa.cli import release_cmd
from agtoosa.workflow import intake


def _ask(current: Optional[str], question: str, interactive: bool) -> str:
    if current or not interactive:
        return current or ""
    try:
        return input(f"{question}\n> ").strip()
    except EOFError:
        return ""


def cmd_init(args: Any, workspace_root: Path) -> int:
    interactive = sys.stdin.isatty() and not getattr(args, "no_input", False) and not args.json
    first_run = not (workspace_root / "docs" / "context" / "product.md").exists()
    ask = interactive and first_run
    facts = intake.detect(workspace_root)
    answers = {
        "name": args.name,
        "goal": _ask(args.goal, "What is this project's goal, in one sentence?", ask),
        "users": _ask(args.users, "Who is it for?", ask),
        "proof": _ask(args.proof, "How will you know it worked?", ask),
        "workflow": _ask(args.workflow, "How should work be tested, reviewed and shipped?", ask),
        "stack": args.stack if facts.brownfield else _ask(args.stack, "Which languages and runtime?", ask),
        "epics": args.epic or ([e for e in [_ask(None, "Name the first epic:", ask)] if e]),
    }
    result = intake.init(workspace_root, answers)
    try:
        result["versioning"] = release_cmd.onboard_versions(args, workspace_root, interactive)
    except release_cmd.ReleaseError as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print(f"\n🧭 AgToosa init ({result['mode']})")
    for f in result["created"]:
        print(f"   • created {f}")
    for f in result["kept"]:
        print(f"   • kept    {f} (not overwritten)")
    print(f"   • {result['versioning']['note']}")
    print("\n   Next: agtoosa status readiness\n")
    return 0


def cmd_goal(args: Any, workspace_root: Path) -> int:
    interactive = sys.stdin.isatty() and not args.json
    outcome = _ask(args.outcome, "What will be true when this is done?", interactive)
    proof = _ask(args.proof, "What observable check will show it?", interactive)
    try:
        result = intake.goal_contract(workspace_root, args.kind, outcome, proof, args.story)
    except ValueError as exc:
        print(f"❌ {exc}")
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
    elif result["created"]:
        print(f"✅ Goal Contract written to {result['path']}")
    else:
        print(f"ℹ️  {result['path']} already exists and was not overwritten")
    return 0


def cmd_readiness(args: Any, workspace_root: Path) -> int:
    report = intake.readiness(workspace_root)
    if getattr(args, "json", False):
        print(json.dumps(report, indent=2))
    else:
        print("\n🚦 Readiness")
        for g in report["gates"]:
            if g["ok"]:
                print(f"   ✅ {g['gate']}")
            else:
                print(f"   ❌ {g['gate']}: {g['detail']}\n      fix: {g['fix']}")
        print(f"\n   {'Ready.' if report['ready'] else 'Not ready yet.'}\n")
    return 0 if report["ready"] else 1
