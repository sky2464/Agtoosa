"""One-command onboarding for a new or existing repository (0.0.3).

``onboard`` is the single ``agtoosa onboard`` entry point for a fresh checkout: it creates
missing project context files, installs agent guardrails, workflow skills and git hooks,
registers the local MCP server in ``.mcp.json``, and indexes the repository into the local
knowledge graph. Every step is idempotent: existing files, user edits and other MCP servers
are kept, and re-running refreshes the managed blocks and the graph.
"""

import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from agtoosa.core.agent_rules import AgentWorkflowEnforcer
from agtoosa.core.safe_write import same_newlines
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.watcher.hooks import install_git_hooks, new_blocking_hooks
from agtoosa.workflow import autopilot
from agtoosa.workflow import hook_guard
from agtoosa.workflow import intake
from agtoosa.workflow import workflow_skills as ws
from agtoosa.workflow import project_layout
from agtoosa.workflow.old_plan import has_old_layout

MCP_FILE = ".mcp.json"
MCP_SERVER: Dict[str, Any] = {"command": "agtoosa", "args": ["mcp"]}
DISPATCH_FILE = Path(".agtoosa") / "dispatch.json"
DISPATCH_PRESETS: Dict[str, Dict[str, Any]] = {
    "claude-code": {"label": "Claude Code", "binaries": ["claude"], "argv": ["claude", "-p"]},
    "codex": {"label": "Codex CLI", "binaries": ["codex"], "argv": ["codex", "exec"]},
    "gemini-cli": {"label": "Gemini CLI", "binaries": ["gemini"], "argv": ["gemini"]},
    "opencode": {"label": "OpenCode", "binaries": ["opencode"], "argv": ["opencode", "run", "--standalone"]},
}
# A dispatch preset must never turn the tool's own permission checks off.
UNSAFE_FLAG = re.compile(
    r"(?i)^(?:--?)?(?:dangerously|danger-full-access|full-auto|yolo|skip[-_]?permission|no[-_]?permission|"
    r"bypass|allow[-_]?all|never[-_]?ask|ask[-_]?for[-_]?approval(?:=|$)\s*never)")
_CLI_ACCEPT: Optional[str] = None
LAST_DISPATCH: Dict[str, Any] = {}


class DispatchPresetError(ValueError):
    pass


def unsafe_flags(argv: List[str]) -> List[str]:
    """Flags in an argv list that disable a tool's permission checks or sandbox."""
    bad = []
    for arg in argv:
        text = str(arg)
        if UNSAFE_FLAG.match(text) or re.search(r"(?i)--dangerously|--yolo|skip-permissions|bypass-approvals|danger-full-access", text):
            bad.append(text)
    return bad


def detect_dispatch_tools() -> List[Dict[str, Any]]:
    """Supported AI CLI tools installed on PATH, each with its safe dispatch preset."""
    found = []
    for tool, spec in DISPATCH_PRESETS.items():
        binary = next((b for b in spec["binaries"] if shutil.which(b)), None)
        if not binary:
            continue
        argv = [binary] + list(spec["argv"][1:])
        if unsafe_flags(argv):
            continue
        found.append({"tool": tool, "label": spec["label"], "binary": binary, "argv": argv})
    return found


def _default_test_command(root: Path) -> str:
    if any(root.glob("tests/test_*.py")) or (root / "pyproject.toml").is_file():
        if (root / ".venv" / "bin" / "python").is_file():
            return ".venv/bin/python -m pytest -q"
        return "python -m pytest -q"
    if (root / "package.json").is_file():
        return "npm test"
    return "python -m pytest -q"


def dispatch_preset(root: Path, tool: str) -> Dict[str, Any]:
    """The .agtoosa/dispatch.json content for one supported tool; refuses unsafe flags."""
    spec = DISPATCH_PRESETS.get(tool)
    if spec is None:
        raise DispatchPresetError(f"unknown dispatch tool '{tool}' (supported: {', '.join(sorted(DISPATCH_PRESETS))})")
    binary = next((b for b in spec["binaries"] if shutil.which(b)), None) or spec["binaries"][0]
    argv = [binary] + list(spec["argv"][1:])
    bad = unsafe_flags(argv)
    if bad:
        raise DispatchPresetError(f"refusing unsafe flag(s) in the {tool} preset: {', '.join(bad)}")
    return {
        "default": tool,
        "adapters": {tool: {"argv": argv}},
        "test_command": _default_test_command(root),
    }


def write_dispatch_preset(root: Path, tool: str) -> Dict[str, Any]:
    """Write the preset only when asked to; never overwrite an existing config."""
    path = root / DISPATCH_FILE
    if path.is_file():
        return {"tool": tool, "path": DISPATCH_FILE.as_posix(), "status": "kept", "config": None}
    config = dispatch_preset(root, tool)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return {"tool": tool, "path": DISPATCH_FILE.as_posix(), "status": "created", "config": config}


def write_mcp_config(root: Path, entry: Optional[Dict[str, Any]] = None) -> str:
    """Ensure ``.mcp.json`` contains the agtoosa MCP server without touching other entries.

    Returns ``created`` (new file), ``updated`` (added agtoosa to an existing file),
    ``kept`` (agtoosa already configured), or ``skipped`` (file is not a JSON object we can
    safely merge into).
    """
    path = root / MCP_FILE
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8") or "{}")
        except (OSError, json.JSONDecodeError):
            return "skipped"
        if not isinstance(data, dict):
            return "skipped"
        servers = data.get("mcpServers")
        if servers is None:
            servers = data["mcpServers"] = {}
        if not isinstance(servers, dict):
            return "skipped"
        if "agtoosa" in servers:
            return "kept"
        servers["agtoosa"] = dict(entry or MCP_SERVER)
        path.write_bytes(same_newlines(path, json.dumps(data, indent=2) + "\n").encode("utf-8"))
        return "updated"
    path.write_text(
        json.dumps({"mcpServers": {"agtoosa": dict(entry or MCP_SERVER)}}, indent=2) + "\n",
        encoding="utf-8",
    )
    return "created"


def _install_agent_files(root: Path, target: str, targets: List[str], workflow_target: Optional[str],
                         with_git_hooks: bool, blocking_hooks: bool) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, bool], bool]:
    """Write the rules, git hooks, Claude Code hook, skills and slash commands."""
    agents = AgentWorkflowEnforcer(root).install_all(targets=targets, with_git_hooks=with_git_hooks)
    git_hooks = install_git_hooks(root, blocking=blocking_hooks) if with_git_hooks else {}
    claude_hook = False
    if target in ("all", "claude"):
        claude_hook = hook_guard.install_claude_hooks(root)
        if claude_hook:
            agents["installed_files"].append(".claude/settings.json")

    workflows = (
        ws.install_workflows(root, target=workflow_target)
        if workflow_target
        else {"installed_files": [], "installed_commands": [], "skipped_user_files": []}
    )
    return agents, workflows, git_hooks, claude_hook


def _attention(root: Path) -> List[Dict[str, str]]:
    """Checks that need a person after setup, each with its fix."""
    from agtoosa.workflow import doctor
    found = [check(root) for check in (doctor.check_docs_case, doctor.check_old_hooks, doctor.check_instructions)]
    unread = project_layout.unread_specs(root)
    if unread:
        found.append({"id": "specs", "status": "warn", "message": f"no story could be read from {', '.join(unread[:3])}",
                      "fix": "start each spec with a heading like '# DEV-012: Title'"})
    return [f for f in found if f["status"] == "warn"]


def file_changes(files: Dict[str, Dict[str, Any]], written: List[str]) -> Dict[str, Any]:
    """What a setup run did to each file, from the digests its transaction kept."""
    new = sorted(rel for rel, e in files.items() if e["before"] is None and e["after"])
    removed = sorted(rel for rel, e in files.items() if e["before"] and e["after"] is None)
    changed = sorted(set(files) - set(new) - set(removed))
    return {"new": new, "changed": changed, "removed": removed, "unchanged": len(set(written) - set(files))}


def onboard(
    root: Path,
    *,
    target: str = "all",
    answers: Optional[Dict[str, Any]] = None,
    build_graph: bool = True,
    clean: bool = False,
    with_git_hooks: bool = True,
    blocking_hooks: bool = False,
    with_mcp: bool = True,
    accept_dispatch: Optional[str] = None,
    prompt: bool = True,
    progress: Optional[Callable[..., Any]] = None,
    mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Set up AgToosa in ``root`` in one idempotent pass and return a JSON-friendly report.

    Hooks that can stop a commit or push are added only with ``blocking_hooks`` (DEV-344).
    ``progress`` is passed to the indexer (DEV-347).
    """
    global _CLI_ACCEPT, LAST_DISPATCH
    root = Path(root).resolve()
    if accept_dispatch is None:
        accept_dispatch = _CLI_ACCEPT
        _CLI_ACCEPT = None
    if mode is not None and mode not in autopilot.MODES:
        raise autopilot.AutopilotError(f"mode must be one of: {', '.join(autopilot.MODES)}")
    kind = autopilot.project_kind(root)
    missing = autopilot.missing_foundations(root, "agents" if target in ("all", "opencode") else target)
    known = autopilot.principles(root)  # read before setup writes, so existing principles stay the requirement
    init_result = intake.init(root, dict(answers or {}))

    # Agent guardrails (same contract as `agtoosa setup` / `agtoosa agent-init`).
    targets = ["agents"] if target == "opencode" else [target]
    workflow_target = target if target in ("agents", "opencode", "claude", "cursor", "windsurf", "copilot", "gemini") else (
        "all" if target == "all" else None
    )
    # Setup files are written inside a transaction, so a removed file is reported and can be put back (DEV-379).
    from agtoosa.workflow import setup_transactions as stx
    tx = None
    try:
        with stx.recording(root) as tx:
            agents, workflows, git_hooks, claude_hook = _install_agent_files(
                root, target, targets, workflow_target, with_git_hooks, blocking_hooks)
    except Exception:
        if tx is not None:  # a failed install puts the managed files back (DEV-410)
            stx.recover(root, tx.id, force=True)
        raise
    activation = autopilot.set_mode(root, mode)  # only after the install succeeded

    mcp_status = write_mcp_config(root) if with_mcp else "skipped"

    detected = detect_dispatch_tools()
    if accept_dispatch is None and prompt and detected and sys.stdin.isatty() and sys.stdout.isatty():
        first = detected[0]
        try:
            answer = input(f"Write a safe dispatch preset for {first['label']} to {DISPATCH_FILE.as_posix()}? [y/N] ")
        except EOFError:
            answer = ""
        if answer.strip().lower() in ("y", "yes"):
            accept_dispatch = first["tool"]
    dispatch: Dict[str, Any] = {"detected": [d["tool"] for d in detected], "offers": detected,
                                "accepted": False, "written": False, "status": "none",
                                "path": DISPATCH_FILE.as_posix(), "config": None, "kept": False}
    if accept_dispatch:
        if accept_dispatch not in {d["tool"] for d in detected}:
            dispatch.update(accepted=True, status="not_detected", error=f"{accept_dispatch} is not installed on PATH")
        else:
            try:
                written = write_dispatch_preset(root, accept_dispatch)
                dispatch.update(accepted=True, written=written["status"] == "created",
                                status=written["status"], config=written["config"],
                                kept=written["status"] == "kept")
            except DispatchPresetError as exc:
                dispatch.update(accepted=True, status="refused", error=str(exc))
    elif detected:
        dispatch["status"] = "offered"
    LAST_DISPATCH = dispatch

    graph: Dict[str, Any] = {"built": False}
    if build_graph:
        db_path = root / ".agtoosa" / "graph.db"
        store = GraphStore(db_path)
        stats = ParserEngine().index_workspace(root, store, clean=clean, progress=progress)
        graph = {
            "built": True,
            "db": db_path.relative_to(root).as_posix(),
            "nodes": stats.total_nodes,
            "edges": stats.total_edges,
            "files_indexed": stats.files_indexed,
        }

    written = [Path(p).resolve().relative_to(root).as_posix() if Path(p).is_absolute() else p
               for p in [*agents["installed_files"], *workflows["installed_files"], *workflows["installed_commands"]]]
    return {
        "workspace": str(root),
        "mode": init_result["mode"],
        "old_layout": has_old_layout(root),
        "init": init_result,
        "placeholders": intake.unfilled_context(root),
        "agents": {
            "installed_files": agents["installed_files"],
            "retired_rules": agents["retired_rules"],
            "workflow_files": workflows["installed_files"],
            "slash_commands": workflows["installed_commands"],
            "skipped_user_files": workflows["skipped_user_files"],
            "git_hooks": git_hooks,
            "hooks_not_added": new_blocking_hooks(root) if with_git_hooks else [],
            "claude_hook": claude_hook,
        },
        "changes": file_changes(tx.files, written),
        "transaction": tx.id,
        "attention": _attention(root),
        "mcp": {"file": MCP_FILE, "status": mcp_status},
        "dispatch": dispatch,
        "graph": graph,
        "autopilot": {**activation, "project": kind, "was_missing": missing, "principles": known},
    }
