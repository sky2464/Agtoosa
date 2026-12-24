"""``agtoosa spec new|quick|approve|amend`` (DEV-227)."""

import json
import sys
from pathlib import Path
from typing import Any, List

from agtoosa.workflow import spec_authoring as sa

ACTIONS = ("new", "quick", "approve", "amend", "verify", "clarify", "checklist", "analyze", "drift")


def _ask_many(question: str) -> List[str]:
    print(f"{question} (empty line to finish)")
    out: List[str] = []
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            break
        if not line:
            break
        out.append(line)
    return out


def cmd_spec_authoring(args: Any, workspace_root: Path) -> int:
    action = args.target
    subject = " ".join(args.subject or [])
    interactive = sys.stdin.isatty() and not args.json
    try:
        if action in ("new", "quick"):
            title = subject
            goal, proof, criteria, tasks = args.goal, args.proof, args.criterion, args.task
            if action == "new" and interactive:
                title = title or input("Story title?\n> ").strip()
                goal = goal or input("What will be true when it is done?\n> ").strip()
                proof = proof or input("How will that be shown?\n> ").strip()
                criteria = criteria or _ask_many("Acceptance criteria")
                tasks = tasks or _ask_many("Tasks, as thin slices")
            result = sa.create(workspace_root, title, goal or "", proof or "", criteria, tasks, quick=action == "quick")
            message = f"✅ {result['story']} written to {result['path']}\n   Next: agtoosa spec approve {result['story']}"
        elif action == "approve":
            result = sa.approve(workspace_root, subject, args.by or "")
            from agtoosa.workflow import plan_sync
            plan_sync.sync_safely(workspace_root, "approve")
            message = f"✅ {result['story']} approved and build-ready"
        elif action in ("clarify", "checklist", "analyze"):
            from agtoosa.workflow import spec_quality as sq
            items = getattr(sq, action)(workspace_root, subject)
            blocking = [i for i in items if i.get("severity") == "must-fix" and i.get("pass", False) is False]
            if args.json:
                print(json.dumps({"story": subject, "action": action, "items": items, "blocking": len(blocking)}, indent=2))
            else:
                for i in items:
                    mark = ("✅" if i["pass"] else "❌") if "pass" in i else "•"
                    body = i.get("item") or i.get("issue")
                    extra = i.get("ask") or i.get("fix") or ""
                    print(f"{mark} [{i['severity']}] {i.get('where', '')} {body}" + (f" -> {extra}" if extra and not i.get("pass") else ""))
                if not items:
                    print(f"✅ {action}: nothing to report for {subject}")
            return 1 if blocking else 0
        elif action == "drift":
            return _drift(args, workspace_root)
        elif action == "verify":
            from agtoosa.security import approvals
            check = approvals.verify(workspace_root, subject, "spec", sa.find_spec(workspace_root, subject))
            result = {"story": subject, **check.to_dict()}
            message = (f"✅ {subject} approval valid (by {result['approver']})" if check.valid
                       else f"🚫 {subject} approval not valid: {check.reason}")
            print(json.dumps(result, indent=2) if args.json else message)
            return 0 if check.valid else 1
        else:
            result = sa.amend(workspace_root, subject, args.note or "")
            message = f"✅ {result['story']} amended" + (" (needs re-approval)" if result["needs_reapproval"] else "")
    except (sa.SpecError, FileExistsError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    print(json.dumps(result, indent=2) if args.json else message)
    return 0


def _drift(args: Any, workspace_root: Path) -> int:
    """Print the drift summary and amendment proposals. Never edits a spec (DEV-279)."""
    from agtoosa.workflow import spec_drift

    try:
        result = spec_drift.run(workspace_root, base_ref=getattr(args, "diff", None) or "HEAD",
                                junit_path=getattr(args, "junit", None))
    except spec_drift.DriftConfigError as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 3
    proposals = spec_drift.propose_amendments(result, result["specs"])
    if args.json:
        print(json.dumps({**spec_drift.public_view(result), "proposals": proposals}, indent=2))
    else:
        print("\n".join(spec_drift.summary_lines(result)))
        for p in proposals:
            where = f"amend {p['story']}" if p["story"] else "new spec"
            print(f"\nProposal ({where}): {p['note']}")
            print("\n".join(f"  {t}" for t in p["tasks"]))
            print(f"  Run: {p['command']}")
    return 1 if result["blocked"] else 0
