"""``agtoosa evidence status|run|claim|check`` (DEV-217)."""

import json
from pathlib import Path
from typing import Any

from agtoosa.core import evidence as ev

ICONS = {ev.PROVEN: "✅", ev.CONTRADICTED: "❌", ev.CLAIMED: "🟨", ev.MISSING: "⬜"}


def cmd_evidence(args: Any, workspace_root: Path) -> int:
    action = getattr(args, "evidence_action", None)
    as_json = getattr(args, "json", False)
    try:
        if action == "run":
            entry = ev.run(workspace_root, args.story, args.criterion, args.test_command, cite=args.cite)
            print(json.dumps(entry, indent=2) if as_json else
                  f"{'✅' if entry['exit_code'] == 0 else '❌'} {args.criterion}: exit {entry['exit_code']} recorded")
            return 0 if entry["exit_code"] == 0 else 1
        if action == "claim":
            entry = ev.claim(workspace_root, args.story, args.criterion, args.note)
            print(json.dumps(entry, indent=2) if as_json else
                  f"🟨 {args.criterion}: claim recorded. A claim is not proof; run `agtoosa evidence run` to prove it.")
            return 0
        if action in ("status", "check"):
            report = ev.status(workspace_root, args.story)
            if as_json:
                print(json.dumps(report, indent=2))
            else:
                for r in report["obligations"]:
                    print(f"{ICONS[r['state']]} {r['criterion']} {r['state']}: {r['reason']}")
                print("\n" + ("All obligations proven." if report["complete"] else
                              "Not complete: " + ", ".join(f"{n} {s}" for s, n in report["counts"].items() if n and s != ev.PROVEN)))
            return 0 if report["complete"] or action == "status" else 1
    except ev.EvidenceError as exc:
        print(json.dumps({"error": str(exc)}) if as_json else f"❌ {exc}")
        return 1
    print("Usage: agtoosa evidence {status,run,claim,check} DEV-n ...")
    return 1
