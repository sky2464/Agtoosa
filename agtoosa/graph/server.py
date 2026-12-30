"""Lightweight Interactive HTTP Server for Agtoosa Studio (Stage 23).

Exposes two-way interactive studio actions:
- GET /: Serves live Agtoosa Studio visualizer.
- GET /api/graph: Dynamic graph data payload.
- POST /api/refactor/prune: Executes safe symbol deletion directly in workspace.
- POST /api/refactor/decouple: Generates and writes interface abstraction.
- POST /api/refactor/rollback: Restores original files from backup snapshot.
- GET /api/refactor/backups: Lists all rollback snapshots.
- GET /api/studio/session: Tells the page whether its session token lets it make changes.
- GET /api/runs, /api/runs/<run-id>: Agent runs, waiting decisions and approval state (never in a read-only Studio).
- GET /api/studio/home|specs|plan|agents: Data for those screens. Without the token, home, specs and plan
  leave out approvals and decision text, and agents is refused.
- POST /api/studio/session|approve|run: Exchange the one-time code, approve a spec, start a dispatch. Approve
  and run need the cookie that only a person's session link gives, and answer 403 without it.

Every POST, and every /api/ GET outside OPEN_API_PATHS, needs the launch's token
in the X-Agtoosa-Token header.
"""

import errno
import hmac
from http.server import HTTPServer, ThreadingHTTPServer, BaseHTTPRequestHandler
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import sys
from typing import Any, Dict, Optional
import urllib.parse

from agtoosa.graph.page_cache import PREPARING_PAGE, StudioPageCache
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.refactor.engine import RefactorEngine, PatchPlan, PatchAction


LOOPBACK_NAMES = {"127.0.0.1", "localhost", "::1"}
ANY_ADDRESS = {"", "0.0.0.0", "::"}
TOKEN_HEADER = "X-Agtoosa-Token"
TOKEN_REFUSAL = "Changes need the link Studio printed when it started."
# Reads that only describe the graph. Any other /api/ read needs the token, so a new
# endpoint returning run logs, diffs or approvals is protected unless listed here.
OPEN_API_PATHS = {"/api/graph", "/api/investigate", "/api/spectral", "/api/curvature", "/api/studio/session",
                  # Spec and plan text is repository content. These leave approvals out without the token.
                  "/api/studio/home", "/api/studio/specs", "/api/studio/plan"}
ACT_PATHS = {"/api/studio/approve", "/api/studio/run"}
ACT_REFUSAL = "Approve and Run need the session link printed when a person starts Studio at a terminal."


def _is_ip_literal(name: str) -> bool:
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return False


class StudioHTTPHandler(BaseHTTPRequestHandler):
    store: GraphStore
    workspace_root: Path
    read_only: bool = False  # scan graphs: the target is not ours to change
    runs: Any = None  # read model over agent runs, passed in at launch; None leaves the endpoints out
    bound_host: str = "127.0.0.1"
    page_cache: Optional[StudioPageCache] = None  # None builds the page inside the request
    session_token: str = ""  # set per launch by run_studio_server; empty refuses everything

    def _has_token(self) -> bool:
        sent = self.headers.get(TOKEN_HEADER) or ""
        if not self.session_token or not sent:
            return False
        return hmac.compare_digest(sent.encode("utf-8", "replace"), self.session_token.encode("utf-8"))

    studio: Any = None  # screens and actions, passed in at launch; None leaves them out
    act_state: Dict[str, str] = {}  # one-time "code" for the session link and the "cookie" it becomes

    def _cookie_name(self) -> str:
        return f"agtoosa_act_{self.server.server_address[1]}"

    def _can_act(self) -> bool:
        secret = self.act_state.get("cookie") or ""
        if not secret or self.read_only or not self._has_token():
            return False
        for part in (self.headers.get("Cookie") or "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == self._cookie_name():
                return hmac.compare_digest(value.encode("utf-8", "replace"), secret.encode("utf-8"))
        return False

    def _claim_session(self, code: str) -> None:
        """Exchange the one-time code for a same-site, script-proof cookie."""
        expected = self.act_state.pop("code", "")
        if not expected or not hmac.compare_digest(code.encode("utf-8", "replace"), expected.encode("utf-8")):
            if expected:
                self.act_state["code"] = expected
            self._send_json({"error": ACT_REFUSAL}, status=403)
            return
        self.act_state["cookie"] = secrets.token_urlsafe(32)
        payload = b'{"can_act": true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Set-Cookie", f"{self._cookie_name()}={self.act_state['cookie']}; "
                                       "HttpOnly; SameSite=Strict; Path=/api/studio")
        self.end_headers()
        self.wfile.write(payload)

    def _studio_view(self, path: str) -> None:
        private = self._has_token()
        name = path.rsplit("/", 1)[-1]
        if name == "home":
            self._send_json(self.studio.home(private))
        elif name == "specs":
            self._send_json(dict(self.studio.specs(private), can_act=self._can_act()))
        elif name == "plan":
            self._send_json(self.studio.plan())
        else:
            self._send_json(dict(self.studio.agents(), can_act=self._can_act()))

    def _refusal(self, write: bool = False) -> Optional[str]:
        """Why this request is refused, or None. Studio has no login, so it trusts only its own pages."""
        host = self.headers.get("Host")
        if host:
            name = (urllib.parse.urlsplit("//" + host).hostname or "").lower()
            trusted = name in LOOPBACK_NAMES or name == self.bound_host
            # A bare IP address cannot be a DNS-rebinding name.
            if not trusted and not (self.bound_host in ANY_ADDRESS and _is_ip_literal(name)):
                return "untrusted Host header"
        origin = self.headers.get("Origin")
        if origin and (not host or urllib.parse.urlsplit(origin).netloc.lower() != host.lower()):
            return "cross-origin request"
        client = getattr(self, "client_address", None)
        if write and client and not ipaddress.ip_address(client[0].split("%")[0]).is_loopback:
            return "changes are only accepted from this machine"
        return None

    def _send_json(self, data: Any, status: int = 200) -> None:
        payload = json.dumps(data).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_OPTIONS(self) -> None:
        # No CORS headers: browsers then block every cross-origin preflight.
        self.send_response(204)
        self.end_headers()

    def do_HEAD(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if self._refusal():
            self.send_response(403)
            self.end_headers()
            return
        if parsed.path in ("/", "/graph_view.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            return
        elif parsed.path in ("/api/graph", "/api/refactor/backups", "/api/spectral", "/api/curvature", "/api/agent/enforce"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            return
        elif parsed.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        self.send_error(404, "Not Found")

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        reason = self._refusal()
        if reason:
            self._send_json({"error": reason}, status=403)
            return
        if parsed.path.startswith("/api/") and parsed.path not in OPEN_API_PATHS and not self._has_token():
            self._send_json({"error": TOKEN_REFUSAL}, status=401)
            return

        if parsed.path in ("/", "/graph_view.html"):
            try:
                if self.page_cache is not None:
                    payload = self.page_cache.current_page()
                else:
                    visualizer = VisualizerEngine(self.store, workspace_root=getattr(self, "workspace_root", None))
                    payload = visualizer.generate_html().encode("utf-8")
                status = 200 if payload is not None else 202
                if payload is None:
                    payload = PREPARING_PAGE.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            except Exception as e:
                self.send_error(500, f"Error rendering graph studio: {e}")
            return

        elif parsed.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        elif parsed.path == "/api/studio/session":
            state = {"read_only": self.read_only, "authorized": self._has_token(), "runs": self.runs is not None}
            if self.studio is not None:
                state["can_act"] = self._can_act()
            self._send_json(state)
            return

        elif self.studio is not None and parsed.path in (
                "/api/studio/home", "/api/studio/specs", "/api/studio/plan", "/api/studio/agents"):
            self._studio_view(parsed.path)
            return

        elif self.runs is not None and parsed.path == "/api/runs":
            self._send_json(self.runs.run_overview())
            return

        elif self.runs is not None and parsed.path.startswith("/api/runs/"):
            found = self.runs.run_detail(urllib.parse.unquote(parsed.path[len("/api/runs/"):]))
            if found is None:
                self._send_json({"error": "no such run"}, status=404)
            else:
                self._send_json(found)
            return

        elif parsed.path == "/api/graph":
            visualizer = VisualizerEngine(self.store, workspace_root=getattr(self, "workspace_root", None))
            data = visualizer.extract_graph_data()
            self._send_json(data)
            return

        elif parsed.path == "/api/refactor/backups":
            backups = [] if self.read_only else RefactorEngine(self.workspace_root).list_backups()
            self._send_json({"backups": backups})
            return

        elif parsed.path == "/api/investigate":
            from agtoosa.workflow.answer_surface import answer_payload
            q = urllib.parse.parse_qs(parsed.query).get("q", [""])[0]
            self._send_json(answer_payload(self.store, q))
            return

        elif parsed.path == "/api/spectral":
            nodes = self.store.get_all_nodes()
            edges = self.store.get_all_edges()
            from agtoosa.graph.spectral import SpectralEngine
            engine = SpectralEngine(nodes, edges)
            fiedler = engine.compute_fiedler_cut()
            sr = engine.compute_spectral_radius()
            entropy = engine.compute_von_neumann_entropy()
            fas = engine.compute_minimum_feedback_arc_set()
            self._send_json({
                "algebraic_connectivity": fiedler["algebraic_connectivity"],
                "is_connected": fiedler["is_connected"],
                "cheeger_conductance": fiedler["cheeger_conductance"],
                "cheeger_bounds": [fiedler["cheeger_lower_bound"], fiedler["cheeger_upper_bound"]],
                "spectral_radius": sr["spectral_radius"],
                "epidemic_threshold": sr["epidemic_threshold"],
                "von_neumann_entropy": entropy,
                "feedback_arc_count": fas["feedback_arc_count"]
            })
            return

        elif parsed.path == "/api/curvature":
            nodes = self.store.get_all_nodes()
            edges = self.store.get_all_edges()
            from agtoosa.graph.curvature import CurvatureEngine
            engine = CurvatureEngine(nodes, edges)
            ric_res = engine.compute_forman_ricci_curvature()
            self._send_json({
                "total_edges": ric_res["total_edges"],
                "average_curvature": ric_res["average_curvature"],
                "bottleneck_count": ric_res["bottleneck_count"],
                "cluster_edge_count": ric_res["cluster_edge_count"],
                "top_bottlenecks": ric_res["top_bottlenecks"][:20]
            })
            return

        self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len) if content_len > 0 else b"{}"

        reason = self._refusal(write=True)
        if reason:
            self._send_json({"error": reason}, status=403)
            return
        if self.read_only:
            self._send_json({"error": "This Studio is read-only: it shows a scan and never writes to the scanned repository."}, status=403)
            return
        path = urllib.parse.urlparse(self.path).path
        if path in ACT_PATHS and not self._can_act():
            self._send_json({"error": ACT_REFUSAL}, status=403)
            return
        if not self._has_token():
            self._send_json({"error": TOKEN_REFUSAL}, status=401)
            return
        # A JSON content type makes any cross-origin caller send a preflight, which fails.
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            self._send_json({"error": "Content-Type must be application/json"}, status=415)
            return
        try:
            req_data = json.loads(body.decode("utf-8"))
            if not isinstance(req_data, dict):
                raise ValueError("the body must be a JSON object")
            self._handle_post(req_data)
        except (ValueError, TypeError) as exc:
            self._send_json({"error": str(exc)}, status=400)

    def _handle_post(self, req_data: Dict[str, Any]) -> None:
        parsed = urllib.parse.urlparse(self.path)

        if self.studio is not None and parsed.path == "/api/studio/session":
            self._claim_session(str(req_data.get("code") or ""))
            return

        if self.studio is not None and parsed.path in ACT_PATHS:
            action = self.studio.approve if parsed.path.endswith("approve") else self.studio.start_run
            self._send_json(action(req_data.get("story")))  # a refusal is a ValueError, answered as 400
            return

        if parsed.path == "/api/refactor/prune":
            # Expects: { node_id, path, name, start_line, dry_run? }. The line only tells two functions of one
            # name apart: the function is found again after a rescan. A test command is never taken from here.
            from agtoosa.refactor.prune import run_prune
            rel_path = req_data.get("path")
            name = req_data.get("name")
            if not rel_path or not name:
                self._send_json({"error": "Missing required fields 'path' and 'name'"}, status=400)
                return

            RefactorEngine(self.workspace_root)._safe_path(str(rel_path))  # a ValueError, answered as 400
            result = run_prune(self.workspace_root, self.store, min_confidence="medium",
                               dry_run=bool(req_data.get("dry_run", False)),
                               only=(str(rel_path), str(name), int(req_data.get("start_line") or 1)))
            self._send_json(result, status=200 if result["status"] in ("applied", "dry_run") else 409)
            return

        elif parsed.path == "/api/refactor/decouple":
            # Expects: { strategy_type, proposed_interface_name, generated_code_stub, target_path? }
            strategy_name = req_data.get("proposed_interface_name", "DecoupledInterface")
            code_stub = req_data.get("generated_code_stub", "")
            target_path = req_data.get("target_path")
            dry_run = bool(req_data.get("dry_run", False))

            if not target_path:
                clean_name = strategy_name.lower().replace("interface", "").replace("protocol", "")
                target_path = f"agtoosa/core/interfaces/{clean_name}.py"

            action = PatchAction(
                action_type="INSERT_INTERFACE",
                file_path=target_path,
                symbol_name=strategy_name,
                code_content=code_stub,
                reason="Interactive Studio Cycle Decoupling Interface Generation"
            )
            plan = PatchPlan(
                plan_id=f"decouple_studio_{re.sub(r'[^A-Za-z0-9_.-]', '_', str(strategy_name))}",
                description=f"Studio 1-click cycle decoupler: {strategy_name}",
                actions=[action]
            )

            refactor_engine = RefactorEngine(self.workspace_root)
            result = refactor_engine.apply_plan(plan, dry_run=dry_run)
            self._send_json(result)
            return

        elif parsed.path == "/api/refactor/rollback":
            backup_id = req_data.get("backup_id")
            if not backup_id:
                self._send_json({"error": "Missing backup_id"}, status=400)
                return

            refactor_engine = RefactorEngine(self.workspace_root)
            success = refactor_engine.rollback(backup_id)
            self._send_json({"success": success, "backup_id": backup_id})
            return

        elif parsed.path == "/api/agent/enforce":
            from agtoosa.core.agent_rules import AgentWorkflowEnforcer
            with_hooks = bool(req_data.get("with_git_hooks", True))
            targets = req_data.get("targets", ["all"])
            ws_root = getattr(self, "workspace_root", None)
            enforcer = AgentWorkflowEnforcer(ws_root)
            result = enforcer.install_all(targets=targets)
            hooks_status = {}
            if with_hooks and ws_root:
                try:
                    from agtoosa.watcher.hooks import install_git_hooks
                    # Hooks that can stop a commit or push need an explicit yes (DEV-344).
                    hooks_status = install_git_hooks(ws_root, blocking=bool(req_data.get("blocking_hooks", False)))
                except Exception:
                    hooks_status = {}
            result["git_hooks_installed"] = hooks_status
            self._send_json(result)
            return

        self.send_error(404, "Not Found")

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy HTTP request logging
        pass


class StudioServer(ThreadingHTTPServer):
    # On Windows this option lets a second server take a port that is in use.
    allow_reuse_address = os.name != "nt"


def run_studio_server(
    store: GraphStore,
    workspace_root: Path,
    port: int = 8080,
    host: str = "127.0.0.1",
    auto_port: bool = True,
    max_retries: int = 100,
    read_only: bool = False,
    runs: Any = None,
    studio: Any = None,
    can_act: bool = False,
) -> HTTPServer:
    """Create and start the Agtoosa Studio HTTP server.

    The returned server's session_token is the secret every change must present. Its page_cache can
    build the page before the first request (``warm_page``).

    ``can_act`` is true only when a person started Studio at a terminal; ``server.act_code`` is then
    the one-time code for the session link, and is empty otherwise.

    If auto_port is True and the requested port is already in use,
    automatically probes and binds to the next available port up to max_retries.
    """
    token = secrets.token_urlsafe(32)  # this launch only; never written to disk
    studio = None if read_only else studio
    act_state: Dict[str, str] = {"code": secrets.token_urlsafe(32)} if studio is not None and can_act else {}
    act_code = act_state.get("code", "")
    visualizer = VisualizerEngine(store, workspace_root=workspace_root)
    page_cache = StudioPageCache(store, workspace_root, visualizer.web_dir, visualizer.generate_html)
    handler_cls = type(
        "ConfiguredStudioHandler",
        (StudioHTTPHandler,),
        {"store": store, "workspace_root": workspace_root, "bound_host": host, "read_only": read_only, "session_token": token,
         "runs": None if read_only else runs,
         "studio": studio, "act_state": act_state, "page_cache": page_cache}
    )

    if port == 0:
        server = StudioServer((host, 0), handler_cls)
        server.daemon_threads = True
        server.session_token, server.act_code, server.page_cache = token, act_code, page_cache
        return server

    current_port = port
    attempts = 0
    while True:
        try:
            server = StudioServer((host, current_port), handler_cls)
            server.daemon_threads = True
            server.session_token, server.act_code, server.page_cache = token, act_code, page_cache
            if current_port != port:
                print(f"⚠️  Port {port} is already in use. Switched to port {current_port}.", flush=True)
            return server
        except OSError as exc:
            is_addr_in_use = (
                getattr(exc, "errno", None) in (errno.EADDRINUSE, 48, 98)
                or "already in use" in str(exc).lower()
            )
            if is_addr_in_use and auto_port and attempts < max_retries:
                attempts += 1
                current_port += 1
                continue
            raise
