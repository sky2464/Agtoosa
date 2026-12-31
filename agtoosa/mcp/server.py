"""Native Model Context Protocol (MCP) Server for AgToosa."""

from pathlib import Path
from typing import Any, Dict, Optional, Set

from agtoosa.cli.graph_cmd import get_default_db_path
from agtoosa.core.context_compiler import ContextCompiler
from agtoosa.core.lifecycle import LifecycleEngine
from agtoosa.graph.store import GraphStore
from agtoosa.mcp.registry import HANDLERS, ToolRegistry
from agtoosa.mcp.results import ToolFailure
from agtoosa.mcp.transport import JsonRpcTransport


class MCPServer(JsonRpcTransport, ToolRegistry):
    """Public entry point: own the workspace and enforce scan policy before dispatch."""

    def __init__(self, workspace_root: Path, db_path: Optional[Path] = None, read_only: bool = False,
                 all_tools: bool = False):
        self.all_tools = all_tools
        self.workspace_root = workspace_root
        self.read_only = read_only
        self.db_path = db_path or get_default_db_path(workspace_root)
        self.store = GraphStore(self.db_path)
        self.compiler = ContextCompiler(self.store)
        self.lifecycle = LifecycleEngine(self.store, workspace_root)
        self.subscriptions: Set[str] = set()

    def _refresh_before_read(self) -> None:
        from agtoosa.workflow import auto_refresh
        auto_refresh.refresh_for_read(self.workspace_root, self.store,
                                      read_only=self.read_only, announce=False)

    def handle_tool_call(self, name: str, args: Dict[str, Any]) -> str:
        if self.read_only and name in self.WRITE_TOOLS:
            return ToolFailure.error(f"{name} is disabled: this server is read-only over a scan.")
        if self.read_only and name == "agtoosa_get_socratic_audit":
            args = {**args, "generate_blueprints": False}
        if name not in self.WRITE_TOOLS:
            self._refresh_before_read()
        handler = HANDLERS.get(name)
        if handler is None:
            return ToolFailure.error(f"Unknown tool: {name}")
        return handler(self, args)
