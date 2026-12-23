"""Adapter contract for dispatched agent runs (DEV-281).

An adapter takes one :class:`AgentRequest` (a prompt, a worktree and the remaining budgets) and returns one
:class:`AgentResult`. The dispatcher judges the worktree itself, so nothing an adapter says can tick a task.

``CommandAdapter`` runs a configured command in the worktree with the prompt on stdin. The command may write
``{"tokens_used": n, "summary": "..."}`` to ``$AGTOOSA_RESULT_FILE``; without it token use is estimated at
four characters per token. The time budget is enforced by killing the process group. ``FakeAdapter`` is for tests.
"""

import contextlib
import json
import os
import signal
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

CHARS_PER_TOKEN = 4


class AdapterConfigError(ValueError):
    pass


@dataclass(frozen=True)
class AgentRequest:
    run_id: str
    story: str
    unit: str
    attempt: int
    prompt: str
    worktree: Path
    token_budget: int
    time_budget_seconds: float


@dataclass
class AgentResult:
    exit_code: int
    output: str = ""
    tokens_used: Optional[int] = None
    timed_out: bool = False
    summary: str = ""


def estimate_tokens(*texts: str) -> int:
    return sum(len(t or "") for t in texts) // CHARS_PER_TOKEN


_watch = threading.local()

SpawnWatcher = Callable[[int, bool], None]


@contextlib.contextmanager
def watching_spawns(watcher: SpawnWatcher) -> Iterator[None]:
    """Report each process group this thread starts (DEV-294): ``(pgid, True)``, then ``(pgid, False)`` once killed."""
    previous = getattr(_watch, "watcher", None)
    _watch.watcher = watcher
    try:
        yield
    finally:
        _watch.watcher = previous


def bounded_run(argv: List[str], cwd: Path, env: Dict[str, str], timeout: float, stdin: str = "") -> "tuple[int, str, bool]":
    """Run without a shell in its own process group; the whole group is killed at the deadline and on return."""
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as out, tempfile.TemporaryFile("w+", encoding="utf-8") as inp:
        inp.write(stdin)
        inp.seek(0)
        try:
            proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=inp, stdout=out, stderr=subprocess.STDOUT,
                                    start_new_session=True)
        except OSError as exc:
            return 127, f"{type(exc).__name__}: {exc}", False
        timed_out = False
        watcher = getattr(_watch, "watcher", None)
        try:
            if watcher:
                watcher(proc.pid, True)
            code = proc.wait(timeout=max(timeout, 0.1))
        except subprocess.TimeoutExpired:
            timed_out, code = True, 124
        finally:
            _kill_group(proc)
            if watcher:
                watcher(proc.pid, False)
        out.seek(0)
        return code, out.read()[-200_000:], timed_out


def _kill_group(proc: "subprocess.Popen[Any]") -> None:
    try:
        if hasattr(os, "killpg"):
            os.killpg(proc.pid, signal.SIGKILL)
        else:  # pragma: no cover - Windows has no process groups here
            proc.kill()
    except (ProcessLookupError, PermissionError, OSError):
        pass
    proc.wait()


class CommandAdapter:
    def __init__(self, name: str, argv: List[str]):
        if not argv or not all(isinstance(a, str) and a for a in argv):
            raise AdapterConfigError(f"adapter '{name}' needs a non-empty argv list")
        self.name, self.argv = name, list(argv)

    def run(self, request: AgentRequest) -> AgentResult:
        with tempfile.TemporaryDirectory(prefix="agtoosa-run-") as tmp:
            result_file = Path(tmp) / "result.json"
            env = dict(os.environ)
            env.update({
                "AGTOOSA_RESULT_FILE": str(result_file),
                "AGTOOSA_TOKEN_BUDGET": str(request.token_budget),
                "AGTOOSA_TIME_BUDGET_SECONDS": str(int(request.time_budget_seconds)),
                # Defence in depth: git refuses every transport, so a run cannot push or fetch by accident.
                "GIT_ALLOW_PROTOCOL": "none",
                "GIT_TERMINAL_PROMPT": "0",
            })
            code, output, timed_out = bounded_run(self.argv, request.worktree, env, request.time_budget_seconds, request.prompt)
            tokens, summary = None, ""
            try:
                data = json.loads(result_file.read_text(encoding="utf-8"))
                tokens = int(data["tokens_used"]) if data.get("tokens_used") is not None else None
                summary = str(data.get("summary", ""))
            except (OSError, ValueError, TypeError, AttributeError):
                pass
            return AgentResult(code, output, tokens, timed_out, summary)


class FakeAdapter:
    """Calls ``script(request)`` in place of a model. The script edits the worktree and may return an AgentResult."""

    def __init__(self, script: Callable[[AgentRequest], Optional[AgentResult]], name: str = "fake"):
        self.name, self.script, self.requests = name, script, []  # type: ignore[var-annotated]

    def run(self, request: AgentRequest) -> AgentResult:
        self.requests.append(request)
        return self.script(request) or AgentResult(0, "ok", tokens_used=10)
