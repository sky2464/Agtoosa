"""Zero-token live status for agent runs (DEV-250).

A tool event becomes one phrase from a fixed vocabulary. The phrase never contains file names, commands or message text,
no model is called, and any failure in the status path is swallowed so it can never block the agent's work.
Sinks: ``.agtoosa/live-status.json`` (read by ``agtoosa status live``) and an optional webhook (host must pass the policy).
"""

import datetime
import json
import os
import re
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Optional

VOCABULARY = ("reading files", "searching", "editing files", "running tests", "running a command", "looking something up",
              "delegating to a helper", "planning", "working")
STATE = Path(".agtoosa") / "live-status.json"
CONFIG = Path(".agtoosa") / "live-status.webhook"
TEST_CMD = re.compile(r"\b(pytest|unittest|npm\s+(run\s+)?test|yarn\s+test|go\s+test|cargo\s+test|mvn\s+test|gradle\s+test|jest|vitest|rspec)\b")
TOOL_PHRASE = {"Read": "reading files", "NotebookRead": "reading files", "Glob": "searching", "Grep": "searching",
               "Edit": "editing files", "MultiEdit": "editing files", "Write": "editing files", "NotebookEdit": "editing files",
               "WebFetch": "looking something up", "WebSearch": "looking something up", "Task": "delegating to a helper",
               "TodoWrite": "planning"}


LINE_LIMIT = 119


def phrase(event: Dict[str, Any]) -> str:
    """Fixed-vocabulary phrase for a tool event. Reads only the tool name and, for Bash, whether it looks like a test run."""
    tool = event.get("tool_name") if isinstance(event, dict) else None
    if not isinstance(tool, str):
        return "working"
    if tool == "Bash":
        cmd = (event.get("tool_input") or {}).get("command", "") if isinstance(event.get("tool_input"), dict) else ""
        return "running tests" if isinstance(cmd, str) and TEST_CMD.search(cmd) else "running a command"
    return TOOL_PHRASE.get(tool, "working")


def record(root: Path, event: Dict[str, Any], now: Optional[datetime.datetime] = None) -> Optional[str]:
    """Update the status file and notify the webhook. Never raises."""
    try:
        text = phrase(event)
        now = now or datetime.datetime.now(datetime.timezone.utc)
        path = root / STATE
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            prior = {}
        data = {"state": text, "since": prior.get("since") if prior.get("state") == text else now.isoformat(),
                "updated": now.isoformat(), "events": int(prior.get("events", 0)) + 1}
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        _webhook(root, data)
        return text
    except Exception:  # noqa: BLE001 - the status path must never break the run
        return None


def _webhook(root: Path, data: Dict[str, Any]) -> None:
    try:
        url = (root / CONFIG).read_text(encoding="utf-8").strip()
    except OSError:
        return
    if not url.startswith("https://"):
        return
    from agtoosa.security import policy as pol
    policy = pol.load(root)
    if policy is not None and not pol.check(policy, "network", url).allow:
        return
    body = json.dumps({"status": data["state"], "updated": data["updated"]}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=2).close()  # noqa: S310


def agent_runs(root: Path) -> Dict[str, Any]:
    """Dispatched runs of the story being worked on (DEV-281). Local only; never sent to the webhook."""
    try:
        data = json.loads((root / ".agtoosa" / "runs" / "active.json").read_text(encoding="utf-8"))
        return {"story": str(data["story"]), "runs": dict(data["runs"])}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _dispatcher_runs(root: Path) -> bool:
    """Whether the process behind the recorded runs still exists; a crash can leave the record behind."""
    try:
        pid = int(json.loads((root / ".agtoosa" / "runs" / "active.json").read_text(encoding="utf-8"))["pid"])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    if os.name != "posix" or pid <= 0:
        return False  # signalling a pid to test it would end it on Windows
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def status_line(root: Path, now: Optional[datetime.datetime] = None) -> str:
    """One line for a shell prompt, under 120 characters; empty when no agent runs (DEV-337)."""
    seen, active = read(root, now), agent_runs(root)
    if seen["idle"] and not _dispatcher_runs(root):
        return ""
    parts = [] if seen["idle"] else [str(seen["state"])]
    if active.get("runs"):
        counts = Counter(str(state).split(" ")[0] for state in active["runs"].values())
        parts.append(f"{active['story']} " + ", ".join(f"{n} {state}" for state, n in sorted(counts.items())))
    text = " ".join("".join(c if c.isprintable() else " " for c in " | ".join(parts)).split())
    return f"agent: {text}"[:LINE_LIMIT] if text else ""


def read(root: Path, now: Optional[datetime.datetime] = None, stale_minutes: int = 10) -> Dict[str, Any]:
    now = now or datetime.datetime.now(datetime.timezone.utc)
    try:
        data = json.loads((root / STATE).read_text(encoding="utf-8"))
        updated = datetime.datetime.fromisoformat(data["updated"])
    except (OSError, ValueError, KeyError):
        return {"state": "no run seen", "idle": True}
    idle = (now - updated).total_seconds() / 60 > stale_minutes
    return {"state": "idle" if idle else data["state"], "since": data.get("since"), "updated": data["updated"], "idle": idle,
            "events": data.get("events", 0)}
