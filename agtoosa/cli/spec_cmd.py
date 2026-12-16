"""``agtoosa spec new|quick|approve|amend`` (DEV-227)."""

import json
import sys
from pathlib import Path
from typing import Any, List

from agtoosa.workflow import spec_authoring as sa

ACTIONS = ("new", "quick", "approve", "amend", "verify")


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
            message = f"✅ {result['story']} written to {result['path']}\n   Next: agtoosa spec approve {result['story']} --by <you>"
        elif action == "approve":
            result = sa.approve(workspace_root, subject, args.by or "")
            message = f"✅ {result['story']} approved and build-ready"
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
    except (sa.SpecError, FileExistsError) as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    print(json.dumps(result, indent=2) if args.json else message)
    return 0
