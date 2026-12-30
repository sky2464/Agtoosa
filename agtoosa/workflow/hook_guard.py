"""Agent-host hook guard (DEV-200): enforce rules before a tool runs instead of asking in prose.

The guard is a pure function over the hook event JSON that Claude Code sends to a
``PreToolUse`` hook. It never reads or echoes tool input in its diagnostics; a denial carries a
stable reason code only, so logs stay secret-safe.
"""

import json
import os
import re
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.security import maintenance
from agtoosa.core.safe_write import same_newlines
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
HUMAN_ONLY_CMD = re.compile(r"\bagtoosa\s+(maintenance\s+(on|off))\b|\bagtoosa\b[^;&|\n]*\soffboard\b[^;&|\n]*\s(--y(es?)?|-y)\b"
                            # Taking a setup back can take the guard itself out.
                            r"|\bagtoosa\b[^;&|\n]*\ssetup\b[^;&|\n]*\stransaction\s+recover\b")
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


# --- Claude's own folders outside the workspace (DEV-298) -------------------------------------

def _project_slug(folder: Path) -> str:
    """Claude Code's folder name for a project: every non-alphanumeric character becomes a hyphen."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(folder))


def _memory_project(workspace_root: Path) -> Path:
    """The folder auto memory is keyed by: the main git checkout, else the workspace itself."""
    start = workspace_root.resolve()
    for folder in (start, *start.parents):
        marker = folder / ".git"
        if marker.is_dir():
            return folder
        if marker.is_file():
            # A linked worktree shares the main checkout's memory. Trust the pointer only when the
            # main repository points back at it, so an edited .git file cannot name another project.
            try:
                gitdir = (folder / marker.read_text(encoding="utf-8").strip().removeprefix("gitdir:").strip()).resolve()
                back = Path((gitdir / "gitdir").read_text(encoding="utf-8").strip()).resolve()
            except (OSError, UnicodeDecodeError):
                return folder
            common = gitdir.parent.parent
            if back == marker and gitdir.parent.name == "worktrees" and common.name == ".git":
                return common.parent
            return folder
    return start


def _scratch_folders(event: Dict[str, Any], workspace_root: Path) -> List[Path]:
    """This project's session scratch folder(s), with only the temp directory itself resolved."""
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR")
    slugs = {_project_slug(workspace_root.resolve())}
    if project_dir:
        slugs.add(_project_slug(Path(project_dir).resolve()))

    reported = event.get("scratchpad_dir")
    if isinstance(reported, str) and reported:
        folder = Path(reported)
        parts = folder.parts
        if (folder.is_absolute() and ".." not in parts and len(parts) > 4 and parts[-1] == "scratchpad"
                and parts[-3] in slugs and re.fullmatch(r"claude(-\d+)?", parts[-4])):
            return [folder.parents[3].resolve() / Path(*parts[-4:])]
        return []

    # Claude Code before 2.1.257 does not report the folder, so derive it.
    session = event.get("session_id")
    if not isinstance(session, str) or not re.fullmatch(r"[A-Za-z0-9-]+", session) or not hasattr(os, "getuid"):
        return []
    temp = os.environ.get("CLAUDE_CODE_TMPDIR") or (sys.platform != "darwin" and os.environ.get("TMPDIR")) or "/tmp"
    base = Path(temp).resolve() / f"claude-{os.getuid()}"
    return [base / slug / session / "scratchpad" for slug in slugs]


def _claude_folder(event: Dict[str, Any], tool_input: Dict[str, Any], workspace_root: Path) -> Optional[Path]:
    """The Claude memory or scratch folder an outside-workspace write lands in, or None."""
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not raw:
        return None
    path = Path(str(raw))
    if not path.is_absolute():
        path = workspace_root / path
    try:
        if is_safe_path(path, workspace_root):
            return None
        config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").resolve()
        memory = config / "projects" / _project_slug(_memory_project(workspace_root)) / "memory"
        # Both readings of ".." must stay inside: as the OS follows it, and as a lexical clean-up would.
        targets = (path.resolve(), Path(os.path.normpath(path)).resolve())
        for folder in (memory, *_scratch_folders(event, workspace_root)):
            if all(t != folder and t.is_relative_to(folder) for t in targets):
                return folder
    except (OSError, RuntimeError, ValueError):
        return None
    return None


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

    claude_folder = None
    if tool == "Bash":
        base = _check_bash(str(tool_input.get("command", "")))
    elif tool in WRITE_TOOLS:
        claude_folder = _claude_folder(event, tool_input, workspace_root)
        base = _check_write(tool_input, workspace_root, block_secrets=pol.block_secrets if pol else True,
                            claude_folder=claude_folder)
    else:
        base = ALLOW
    if not base.allow or pol is None:
        return base
    return _check_policy(pol, tool, tool_input, workspace_root, claude_folder)


def _check_policy(pol: "policy_mod.Policy", tool: str, tool_input: Dict[str, Any], root: Path,
                  claude_folder: Optional[Path] = None) -> Decision:
    if claude_folder is not None:
        # paths.allow lists places in the repository, so only paths.deny applies out here.
        pol = replace(pol, path_allow=[])
    checks = [("tool", tool)]
    if tool == "Bash":
        checks.append(("command", str(tool_input.get("command", ""))))
    elif tool in WRITE_TOOLS:
        raw = tool_input.get("file_path") or tool_input.get("notebook_path")
        if raw:
            path = Path(str(raw))
            checks.append(("path", str(path if path.is_absolute() else root / path)))
            if claude_folder is not None:
                root = claude_folder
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


def _check_write(tool_input: Dict[str, Any], workspace_root: Path, block_secrets: bool = True,
                 claude_folder: Optional[Path] = None) -> Decision:
    raw_path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if raw_path:
        path = Path(str(raw_path))
        if not path.is_absolute():
            path = workspace_root / path
        if claude_folder is not None:
            if is_sensitive_filename(path) or is_sensitive_filename(path.resolve()):
                return _deny("sensitive_file")
        else:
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
    path.write_bytes(same_newlines(path, json.dumps(settings, indent=2) + "\n").encode("utf-8"))
    return True


def without_our_hooks(settings: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The settings without the AgToosa hook entries, or None when they hold none."""
    hooks = settings.get("hooks")
    entries = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
    if not isinstance(entries, list):
        return None
    kept = [e for e in entries if not (isinstance(e, dict) and _is_ours(e))]
    if len(kept) == len(entries):
        return None
    left = {key: value for key, value in hooks.items() if key != "PreToolUse" or kept}
    if kept:
        left["PreToolUse"] = kept
    out = {key: value for key, value in settings.items() if key != "hooks" or left}
    if left:
        out["hooks"] = left
    return out


def uninstall_claude_hooks(workspace_root: Path) -> bool:
    """Remove only the AgToosa hook entries; leave everything else in place."""
    path = workspace_root / ".claude" / "settings.json"
    if not path.exists():
        return False
    try:
        settings = json.loads(path.read_text(encoding="utf-8") or "{}")
    except json.JSONDecodeError:
        return False
    left = without_our_hooks(settings) if isinstance(settings, dict) else None
    if left is None:
        return False
    path.write_bytes(same_newlines(path, json.dumps(left, indent=2) + "\n").encode("utf-8"))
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
