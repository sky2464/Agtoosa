"""``agtoosa policy init|show|check|migrate`` (DEV-237)."""

import json
from pathlib import Path
from typing import Any

from agtoosa.security import policy as pol


def cmd_policy(args: Any, workspace_root: Path) -> int:
    action = getattr(args, "policy_action", None)
    as_json = getattr(args, "json", False)
    path = workspace_root / pol.POLICY_FILE
    try:
        if action == "init":
            if path.exists():
                print(f"❌ {pol.POLICY_FILE} already exists; not overwriting")
                return 1
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(pol.default_text(), encoding="utf-8")
            print(f"✅ Wrote {pol.POLICY_FILE}. Edit it yourself; agents cannot change it through the hook.")
            return 0
        if action == "migrate":
            if not path.is_file():
                print("ℹ️  No policy file to migrate")
                return 1
            data, steps = pol.migrate(pol.parse_yaml(path.read_text(encoding="utf-8")))
            pol.from_dict(data)  # validate the result before writing
            if steps:
                path.with_suffix(".yml.bak").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
                path.write_text(pol.dump_yaml(data), encoding="utf-8")
            print(f"✅ Migrated from version {steps[0]} to {pol.CURRENT_VERSION}" if steps else "✅ Already current")
            return 0
        if action == "show":
            policy = pol.load(workspace_root)
            boundary = pol.claim_boundary()
            if as_json:
                print(json.dumps({"present": policy is not None, "claims": boundary}, indent=2))
            else:
                print("Policy: " + (str(pol.POLICY_FILE) if policy else "none (built-in guard only)"))
                for label in ("enforced", "advisory"):
                    print(f"\n{label.capitalize()}:")
                    for line in boundary[label]:
                        print(f"  - {line}")
            return 0
        if action == "check":
            policy = pol.load(workspace_root) or pol.from_dict(pol.DEFAULT_POLICY)
            verdict = pol.check(policy, args.kind, args.value, workspace_root)
            print(json.dumps(verdict.to_dict()) if as_json else
                  ("✅ allowed" if verdict.allow else f"🚫 denied: {verdict.reason} ({verdict.rule})"))
            return 0 if verdict.allow else 2
    except pol.PolicyError as exc:
        print(json.dumps({"error": str(exc)}) if as_json else f"❌ {exc}")
        return 1
    print("Usage: agtoosa policy {init,show,check,migrate}")
    return 1
