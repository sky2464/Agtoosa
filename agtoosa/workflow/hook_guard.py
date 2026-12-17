"""Agent-host hook guard (DEV-200): enforce rules before a tool runs instead of asking in prose.

The guard is a pure function over the hook event JSON that Claude Code sends to a
``PreToolUse`` hook. It never reads or echoes tool input in its diagnostics; a denial carries a
stable reason code only, so logs stay secret-safe.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.security import maintenance
from agtoosa.core.security import SECRET_PATTERNS, is_safe_path, is_sensitive_filename
from agtoosa.security import policy as policy_mod

HOOK_COMMAND_PREFIX = "agtoosa hook"
PRE_TOOL_COMMAND = f"{HOOK_COMMAND_PREFIX} pre-tool-use"

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}

DANGEROUS_GIT = [
    (re.compile(r"\bgit\s+push\b.*(--force\b|--force-with-lease\b|\s-f\b|--mirror\b|--delete\b)"), "dangerous_git_push"),
    (re.compile(r"\bgit\s+reset\s+--hard\b"), "dangerous_git_reset"),
    (re.compile(r"\bgit\s+clean\b.*\s-[a-z]*f"), "dangerous_git_clean"),
    (re.compile(r"\bgit\s+branch\s+-D\b"), "dangerous_git_branch_delete"),
    (re.compile(r"\bgit\s+(checkout|restore)\s+(--\s+)?\.(\s|$)"), "dangerous_git_discard_all"),
    (re.compile(r"\bgit\s+(commit|push|merge|rebase)\b.*--no-verify\b"), "bypass_git_hooks"),
]
# State an agent must never write: signed approvals, the signing key and the policy contract.
PROTECTED_PARTS = ((".agtoosa", "approvals"), (".agtoosa", "policy.yml"), (".agtoosa", "policy.yaml"), (".agtoosa", "maintenance.json"),
                   (".agtoosa", "undo"), (".agtoosa", "checkpoints"), (".agtoosa", "overrides", "approved.json"), (".agtoosa", "overrides", "log.jsonl"))
PROTECTED_MENTION = re.compile(r"\.agtoosa/(approvals|policy\.ya?ml|maintenance\.json|undo|checkpoints/|overrides/(approved\.json|log\.jsonl)|agents/[^\s/]+/(soul|persona)\.md)|approval\.key")
WRITE_VERB = re.compile(r"(>|\btee\b|\bcp\b|\bmv\b|\brm\b|\bsed\s+-\S*i|\bdd\b|\bpython\d*\b|\bperl\b|\bnode\b|\bruby\b|\bchmod\b|\btouch\b|\bln\b)")
HUMAN_ONLY_CMD = re.compile(r"\bagtoosa\s+(spec\s+approve|maintenance\s+(on|off))\b")
DANGEROUS_RM = re.compile(r"\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*|-[a-zA-Z]*f[a-zA-Z]*r[a-zA-Z]*)\s+(/|~|\$HOME|\.)(\s|$|/\*)")


@dataclass(frozen=True)
class Decision:
    allow: bool
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"allow": self.allow, "reason": self.reason}


ALLOW = Decision(True)


def _deny(code: str) -> Decision:
    return Decision(False, code)


def _has_secret(text: str) -> bool:
    return any(pattern.search(text) for pattern, _ in SECRET_PATTERNS)


def evaluate(event: Dict[str, Any], workspace_root: Path) -> Decision:
    """Decide whether a tool call may run. Unknown tools and malformed events are allowed."""
    tool = event.get("tool_name") or ""
    tool_input = event.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        return ALLOW

    try:
        pol = policy_mod.load(workspace_root)
    except (policy_mod.PolicyError, OSError):
        # A broken contract must not silently turn enforcement off for the risky tools.
        return _deny("policy_invalid") if tool == "Bash" or tool in WRITE_TOOLS else ALLOW

    if tool == "Bash":
        base = _check_bash(str(tool_input.get("command", "")))
    elif tool in WRITE_TOOLS:
        base = _check_write(tool_input, workspace_root, block_secrets=pol.block_secrets if pol else True)
    else:
        base = ALLOW
    if not base.allow or pol is None:
        return base
    return _check_policy(pol, tool, tool_input, workspace_root)


def _check_policy(pol: "policy_mod.Policy", tool: str, tool_input: Dict[str, Any], root: Path) -> Decision:
    checks = [("tool", tool)]
    if tool == "Bash":
        checks.append(("command", str(tool_input.get("command", ""))))
    elif tool in WRITE_TOOLS:
        raw = tool_input.get("file_path") or tool_input.get("notebook_path")
        if raw:
            path = Path(str(raw))
            checks.append(("path", str(path if path.is_absolute() else root / path)))
    elif isinstance(tool_input.get("url"), str):
        checks.append(("network", tool_input["url"]))
    for kind, value in checks:
        verdict = policy_mod.check(pol, kind, value, root)
        if not verdict.allow:
            return _deny(f"{verdict.reason}[{verdict.rule}]")
    return ALLOW


def _check_bash(command: str) -> Decision:
    if HUMAN_ONLY_CMD.search(command):
        return _deny("approval_is_human_only")
    if PROTECTED_MENTION.search(command) and WRITE_VERB.search(command):
        return _deny("protected_state")
    for pattern, code in DANGEROUS_GIT:
        if pattern.search(command):
            return _deny(code)
    if DANGEROUS_RM.search(command):
        return _deny("dangerous_rm")
    return ALLOW


def _check_write(tool_input: Dict[str, Any], workspace_root: Path, block_secrets: bool = True) -> Decision:
    raw_path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if raw_path:
        path = Path(str(raw_path))
        if not path.is_absolute():
            path = workspace_root / path
        if not is_safe_path(path, workspace_root):
            return _deny("path_outside_workspace")
        if is_sensitive_filename(path):
            return _deny("sensitive_file")
        try:
            rel = path.resolve(strict=False).relative_to(workspace_root.resolve())
            if rel.parts and rel.parts[0] == ".git":
                return _deny("git_internals")
            if any(rel.parts[: len(p)] == p for p in PROTECTED_PARTS):
                return _deny("protected_state")
            if rel.parts[:2] == (".agtoosa", "agents") and rel.name in ("soul.md", "persona.md"):
                return _deny("protected_state")
            if maintenance.blocks(workspace_root, rel.as_posix()):
                return _deny("framework_file_protected")
        except ValueError:
            return _deny("path_outside_workspace")

    chunks: List[str] = []
    for key in ("content", "new_string", "new_source"):
        value = tool_input.get(key)
        if isinstance(value, str):
            chunks.append(value)
    for edit in tool_input.get("edits") or []:
        if isinstance(edit, dict) and isinstance(edit.get("new_string"), str):
            chunks.append(edit["new_string"])
    if block_secrets and any(_has_secret(c) for c in chunks):
        return _deny("secret_in_content")
    return ALLOW


# --- Claude Code settings installation -------------------------------------------------------

def _is_ours(hook_entry: Dict[str, Any]) -> bool:
    return any(
        str(h.get("command", "")).startswith(HOOK_COMMAND_PREFIX)
        for h in hook_entry.get("hooks", [])
        if isinstance(h, dict)
    )


def install_claude_hooks(workspace_root: Path) -> bool:
    """Merge the AgToosa PreToolUse hook into ``.claude/settings.json`` without touching other keys."""
    path = workspace_root / ".claude" / "settings.json"
    settings: Dict[str, Any] = {}
    if path.exists():
        try:
            settings = json.loads(path.read_text(encoding="utf-8") or "{}")
        except json.JSONDecodeError:
            return False  # never overwrite a file we cannot parse
        if not isinstance(settings, dict):
            return False
    hooks = settings.setdefault("hooks", {})
    entries = hooks.setdefault("PreToolUse", [])
    entries[:] = [e for e in entries if not (isinstance(e, dict) and _is_ours(e))]
    entries.append({
        "matcher": "Bash|Write|Edit|MultiEdit|NotebookEdit|WebFetch|WebSearch",
        "hooks": [{"type": "command", "command": PRE_TOOL_COMMAND}],
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    return True


def uninstall_claude_hooks(workspace_root: Path) -> bool:
    """Remove only the AgToosa hook entries; leave everything else in place."""
    path = workspace_root / ".claude" / "settings.json"
    if not path.exists():
        return False
    try:
        settings = json.loads(path.read_text(encoding="utf-8") or "{}")
    except json.JSONDecodeError:
        return False
    entries = settings.get("hooks", {}).get("PreToolUse", [])
    kept = [e for e in entries if not (isinstance(e, dict) and _is_ours(e))]
    if len(kept) == len(entries):
        return False
    if kept:
        settings["hooks"]["PreToolUse"] = kept
    else:
        settings["hooks"].pop("PreToolUse", None)
        if not settings["hooks"]:
            settings.pop("hooks")
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    return True


def claude_hooks_installed(workspace_root: Path) -> bool:
    path = workspace_root / ".claude" / "settings.json"
    if not path.exists():
        return False
    try:
        settings = json.loads(path.read_text(encoding="utf-8") or "{}")
    except json.JSONDecodeError:
        return False
    return any(isinstance(e, dict) and _is_ours(e) for e in settings.get("hooks", {}).get("PreToolUse", []))
