"""``agtoosa hook`` — agent-host hook entrypoint and installer (DEV-200)."""

import json
import sys
from pathlib import Path
from typing import Any

from agtoosa.workflow import hook_guard


def cmd_hook(args: Any, workspace_root: Path) -> int:
    action = getattr(args, "hook_action", None)
    if action == "pre-tool-use":
        return _pre_tool_use(workspace_root)
    if action == "install":
        ok = hook_guard.install_claude_hooks(workspace_root)
        print("✅ Claude Code PreToolUse hook installed in .claude/settings.json" if ok
              else "⚠️  .claude/settings.json is not valid JSON; left unchanged")
        return 0 if ok else 1
    if action == "uninstall":
        removed = hook_guard.uninstall_claude_hooks(workspace_root)
        print("✅ AgToosa hook removed" if removed else "ℹ️  No AgToosa hook found")
        return 0
    if action == "status":
        installed = hook_guard.claude_hooks_installed(workspace_root)
        if getattr(args, "json", False):
            print(json.dumps({"claude_pre_tool_use": installed}))
        else:
            print(f"Claude Code PreToolUse hook: {'installed' if installed else 'not installed'}")
        return 0
    print("Usage: agtoosa hook {pre-tool-use,install,uninstall,status}")
    return 1


def _pre_tool_use(workspace_root: Path) -> int:
    """Exit 0 to allow, 2 to block (Claude Code shows stderr to the agent). Fails open on bad input."""
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return 0
    if not isinstance(event, dict):
        return 0
    cwd = event.get("cwd")
    root = Path(cwd) if isinstance(cwd, str) and cwd else workspace_root
    decision = hook_guard.evaluate(event, root)
    if decision.allow:
        return 0
    print(
        f"🚫 AgToosa guard: blocked (event=pre-tool-use, reason={decision.reason}). "
        "Ask the user to run it themselves or change the plan.",
        file=sys.stderr,
    )
    return 2
