"""Domain handlers share workspace services without depending on the MCP transport."""

from pathlib import Path
from typing import Protocol

from agtoosa.core.context_compiler import ContextCompiler
from agtoosa.core.lifecycle import LifecycleEngine
from agtoosa.graph.store import GraphStore


class ToolContext(Protocol):
    """Services available to a handler after the server applies its scan policy."""

    workspace_root: Path
    store: GraphStore
    compiler: ContextCompiler
    lifecycle: LifecycleEngine
