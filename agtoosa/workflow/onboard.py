"""One-command onboarding for a new or existing repository (0.0.3).

``onboard`` is the single ``agtoosa onboard`` entry point for a fresh checkout: it creates
missing project context files, installs agent guardrails, workflow skills and git hooks,
registers the local MCP server in ``.mcp.json``, and indexes the repository into the local
knowledge graph. Every step is idempotent: existing files, user edits and other MCP servers
are kept, and re-running refreshes the managed blocks and the graph.
"""

import json
from pathlib import Path
from typing import Any, Dict, Optional

from agtoosa.core.agent_rules import AgentWorkflowEnforcer
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.watcher.hooks import install_git_hooks
from agtoosa.workflow import hook_guard
from agtoosa.workflow import intake
from agtoosa.workflow import workflow_skills as ws

MCP_FILE = ".mcp.json"
MCP_SERVER: Dict[str, Any] = {"command": "agtoosa", "args": ["mcp"]}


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
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return "updated"
    path.write_text(
        json.dumps({"mcpServers": {"agtoosa": dict(entry or MCP_SERVER)}}, indent=2) + "\n",
        encoding="utf-8",
    )
    return "created"


def onboard(
    root: Path,
    *,
    target: str = "all",
    answers: Optional[Dict[str, Any]] = None,
    build_graph: bool = True,
    clean: bool = False,
    with_git_hooks: bool = True,
    with_mcp: bool = True,
) -> Dict[str, Any]:
    """Set up AgToosa in ``root`` in one idempotent pass and return a JSON-friendly report."""
    root = Path(root).resolve()
    init_result = intake.init(root, dict(answers or {}))

    # Agent guardrails (same contract as `agtoosa setup` / `agtoosa agent-init`).
    targets = ["agents"] if target == "opencode" else [target]
    enforcer = AgentWorkflowEnforcer(root)
    agents = enforcer.install_all(targets=targets, with_git_hooks=with_git_hooks)
    git_hooks = install_git_hooks(root) if with_git_hooks else {}
    claude_hook = False
    if target in ("all", "claude"):
        claude_hook = hook_guard.install_claude_hooks(root)
        if claude_hook:
            agents["installed_files"].append(".claude/settings.json (PreToolUse guard hook)")

    workflow_target = target if target in ("agents", "opencode", "claude") else (
        "all" if target == "all" else None
    )
    workflows = (
        ws.install_workflows(root, target=workflow_target)
        if workflow_target
        else {"installed_files": [], "installed_commands": [], "skipped_user_files": []}
    )

    mcp_status = write_mcp_config(root) if with_mcp else "skipped"

    graph: Dict[str, Any] = {"built": False}
    if build_graph:
        db_path = root / ".agtoosa" / "graph.db"
        store = GraphStore(db_path)
        stats = ParserEngine().index_workspace(root, store, clean=clean)
        graph = {
            "built": True,
            "db": str(db_path.relative_to(root)),
            "nodes": stats.total_nodes,
            "edges": stats.total_edges,
            "files_indexed": stats.files_indexed,
        }

    return {
        "workspace": str(root),
        "mode": init_result["mode"],
        "init": init_result,
        "placeholders": intake.unfilled_context(root),
        "agents": {
            "installed_files": agents["installed_files"],
            "workflow_files": workflows["installed_files"],
            "slash_commands": workflows["installed_commands"],
            "skipped_user_files": workflows["skipped_user_files"],
            "git_hooks": git_hooks,
            "claude_hook": claude_hook,
        },
        "mcp": {"file": MCP_FILE, "status": mcp_status},
        "graph": graph,
    }
