"""MCP tool outcomes that keep direct handle_tool_call callers string-compatible."""

import json
from typing import Any

from agtoosa.core.security import redact_secrets


class ToolFailure(str):
    """A failed tool invocation, distinct from successful text of any shape."""

    @classmethod
    def error(cls, message: str, *, indent: int | None = None) -> "ToolFailure":
        return cls(json.dumps({"error": redact_secrets(message)}, indent=indent))


def tool_result(text: str) -> dict[str, Any]:
    """Encode only explicit failures as MCP errors, never inspect successful text."""
    result: dict[str, Any] = {"content": [{"type": "text", "text": str(text)}]}
    if isinstance(text, ToolFailure):
        result["isError"] = True
    return result


__benchmark_args__ = {"tool_result": (ToolFailure.error("Unknown tool: example"),)}
