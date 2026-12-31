"""JSON-RPC framing, MCP requests, subscriptions and stdio error isolation."""

import json
import sys
from typing import Any, Dict, Optional

from agtoosa import __version__
from agtoosa.mcp.results import ToolFailure, tool_result


class JsonRpcTransport:
    """Protocol methods for the MCP server; tool execution stays behind handle_tool_call."""

    def notify_resource_updated(self, uri: str) -> None:
        """Send a JSON-RPC notification to clients when a subscribed resource updates."""
        if uri in self.subscriptions:
            notification = {
                "jsonrpc": "2.0",
                "method": "notifications/resources/updated",
                "params": {"uri": uri}
            }
            try:
                sys.stdout.write(json.dumps(notification) + "\n")
                sys.stdout.flush()
            except OSError:
                pass

    @staticmethod
    def _error(msg_id: Any, code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}

    def _call_tool(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """DEV-315: run one tool; a failure becomes a result the assistant can read."""
        import contextlib
        from agtoosa.core.security import redact_secrets
        try:
            with contextlib.redirect_stdout(sys.stderr):
                text = self.handle_tool_call(name, args)
        except (Exception, SystemExit) as exc:
            kind = type(exc).__name__
            sys.stderr.write(redact_secrets(f"agtoosa-mcp: tool {name} failed: {kind}") + "\n")
            line = " ".join(redact_secrets(f"{name} failed: {kind}: {exc}").split())[:300]
            text = ToolFailure(line)
        return tool_result(text)

    def handle_message(self, msg: Any) -> Optional[Dict[str, Any]]:
        # DEV-315: check the shape of every message before using it.
        if not isinstance(msg, dict):
            return self._error(None, -32600, "Invalid Request: a message must be a JSON object")
        msg_id = msg.get("id")
        has_id = "id" in msg and msg_id is not None
        method = msg.get("method")
        if not isinstance(method, str):
            return self._error(msg_id, -32600, "Invalid Request: method must be text") if has_id else None
        params = msg.get("params", {})
        if "params" in msg and not isinstance(params, dict):
            return self._error(msg_id, -32602, "Invalid params: params must be an object") if has_id else None
        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}} if has_id else None
        if method == "tools/call":
            tool_name = params.get("name")
            tool_args = params.get("arguments", {})
            if not isinstance(tool_name, str) or not tool_name:
                return self._error(msg_id, -32602, "Invalid params: tool name is required") if has_id else None
            if "arguments" in params and not isinstance(tool_args, dict):
                return self._error(msg_id, -32602, "Invalid params: arguments must be an object") if has_id else None
            result = self._call_tool(tool_name, tool_args)
            return {"jsonrpc": "2.0", "id": msg_id, "result": result} if has_id else None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {},
                        "resources": {"subscribe": True, "listChanged": True}
                    },
                    "serverInfo": {"name": "agtoosa-mcp", "version": __version__}
                }
            }
        elif method == "notifications/initialized":
            return None
        elif method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {"tools": self.listed_tools()}
            }
        elif method == "resources/templates/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"resourceTemplates": [{
                "uriTemplate": "agtoosa://graph/{report}",
                "name": "Graph reports",
                "description": "Use trust for versioned coverage and freshness without refreshing, or stats for counts.",
                "mimeType": "application/json",
            }]}}
        elif method == "resources/list":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "resources": [
                        {
                            "uri": "agtoosa://graph/stats",
                            "name": "Knowledge Graph Stats",
                            "mimeType": "application/json"
                        },
                        {
                            "uri": "agtoosa://graph/review",
                            "name": "Live Review Verdict",
                            "mimeType": "application/json"
                        }
                    ]
                }
            }
        elif method == "resources/subscribe":
            uri = params.get("uri")
            if uri:
                self.subscriptions.add(uri)
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        elif method == "resources/unsubscribe":
            uri = params.get("uri")
            if uri and uri in self.subscriptions:
                self.subscriptions.remove(uri)
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        elif method == "resources/read":
            uri = params.get("uri")
            # Refreshing before a trust check would hide the staleness being measured.
            if not self.read_only and uri != "agtoosa://graph/trust":
                self._refresh_before_read()
            if uri == "agtoosa://graph/trust":
                from agtoosa.graph.trust_report import report
                text = json.dumps(report(self.workspace_root, self.store), indent=2)
            elif uri == "agtoosa://graph/stats":
                text = json.dumps(self.store.get_stats().to_dict(), indent=2)
            elif uri == "agtoosa://graph/review":
                text = json.dumps({"error": "disabled: read-only over a scan"} if self.read_only else self.lifecycle.review(), indent=2)
            else:
                text = json.dumps({"error": f"Resource not found: {uri}"})
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "contents": [{"uri": uri, "mimeType": "application/json", "text": text}]
                }
            }

        if msg_id is not None:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"}
            }
        return None

    MAX_LINE_BYTES = 1024 * 1024  # 1MB limit to prevent DoS memory exhaustion

    def run_stdio(self) -> None:
        """Run standard stdio message loop with input bounds."""
        for line in sys.stdin:
            if len(line) > self.MAX_LINE_BYTES:
                continue
            line_str = line.strip()
            if not line_str:
                continue
            resp = self._answer_line(line_str)
            if resp:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()

    def _answer_line(self, line_str: str) -> Optional[Dict[str, Any]]:
        """DEV-315: one bad line gets its own error and never stops the loop."""
        from agtoosa.core.security import redact_secrets
        try:
            msg = json.loads(line_str)
        except (ValueError, RecursionError):
            return self._error(None, -32700, "Parse error")
        try:
            return self.handle_message(msg)
        except Exception as exc:
            sys.stderr.write(redact_secrets(f"agtoosa-mcp: request failed: {type(exc).__name__}") + "\n")
            msg_id = msg.get("id") if isinstance(msg, dict) else None
            return self._error(msg_id, -32603, "Internal error") if msg_id is not None else None
