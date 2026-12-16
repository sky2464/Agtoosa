"""``agtoosa build`` and ``agtoosa task add`` (DEV-228)."""

import json
import sys
from pathlib import Path
from typing import Any

from agtoosa.workflow import build_loop as bl


def cmd_build_story(args: Any, workspace_root: Path) -> int:
    try:
        if args.done:
            result = bl.complete_task(workspace_root, args.story, args.test or "", expedite=args.expedite)
            message = (f"✅ {result['task']} done and committed as {result['commit']} "
                       f"({result['done']}/{result['total']})")
        else:
            result = bl.next_task(workspace_root, args.story)
            if result["task"] is None:
                message = f"✅ {args.story}: all {result['total']} tasks are ticked. Next: agtoosa review"
            else:
                message = (f"\n▶ {args.story} {result['task']}: {result['description']}\n"
                           f"  {result['open']} of {result['total']} open. Write the test first, make it pass, "
                           f"stage the slice, then:\n"
                           f"  agtoosa build {args.story} --done --test \"<test command>\"\n")
    except bl.BuildError as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    print(json.dumps(result, indent=2) if args.json else message)
    return 0


def cmd_task(args: Any, workspace_root: Path) -> int:
    title = " ".join(args.title or [])
    if not title and sys.stdin.isatty() and not args.json:
        title = input("What needs doing?\n> ").strip()
    try:
        result = bl.add_task(workspace_root, title, kind=args.type, now=args.now)
    except bl.BuildError as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    print(json.dumps(result, indent=2) if args.json else
          f"✅ {result['task']} ({result['type']}, {result['state']}) added to docs/Master-Plan.md")
    return 0
