"""Dispatch an approved spec as bounded agent runs (DEV-281).

Each unit (a work package, or an open task when the spec has none) runs in its own git worktree on its own
``agtoosa/run/...`` branch. A unit is accepted only when its changes stay inside what it may touch and both the
test command and the architecture gate pass; it is then merged into ``agtoosa/story/DEV-n``, checked again there,
and only then ticked. Nothing is pushed and nothing is merged into the branch the person has checked out.

A run that does not pass leaves a handoff note that the next attempt reads. Only a usage limit moves a unit to the
next ``fallback`` adapter (DEV-296).

The guards detect what a run did and refuse it. They are not a sandbox: an agent runs with this user's
permissions, so a hostile one needs OS-level isolation around the adapter command.
"""

import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from agtoosa.core.local_process import command_argv, replace_when_free
from agtoosa.core.security import redact_secrets
from agtoosa.core.untrusted import quote_for_prompt
from agtoosa.security import approvals
from agtoosa.security import policy as pol
from agtoosa.workflow import agent_adapters as aa
from agtoosa.workflow.agent_routing import RoutingError
from agtoosa.workflow import build_loop as bl
from agtoosa.workflow import dispatch_recovery as dr
from agtoosa.workflow import handoff as ho
from agtoosa.workflow import live_status as ls
from agtoosa.workflow import routed_dispatch as rd
from agtoosa.workflow import run_metrics as rm
from agtoosa.workflow import run_queue as rq
from agtoosa.workflow import spec_model as sm
from agtoosa.workflow import work_packages as wp
from agtoosa.workflow.lane_gate import (  # noqa: F401 - callers also reach these through this module
    GUARDED_FILES, architecture_gate, refused_paths,
    check_env as _check_env, last_lines as _tail, local_settings as _local_settings,
)
from agtoosa.workflow.project_manager import PM_DIR

CONFIG = Path(".agtoosa") / "dispatch.json"
RUNS = Path(".agtoosa") / "runs"
ACTIVE = RUNS / "active.json"
JOURNAL = Path(".agtoosa") / "runs.jsonl"
LOCK = dr.LOCK

GUARDED_DIRS = ("approvals", "overrides", "hooks")

# Compare real dispatch planning on both Git trees without launching an agent.
__benchmark_args__ = {
    "settings_from": ({"test_command": "python -m pytest tests/test_orchestration.py -q", "parallel": 2},),
    "adapter_from": ({"default": "local", "adapters": {"local": {"argv": ["agent", "--stdio"]}}},),
    "units_of": ({
        "tasks": [{"id": "1.1", "done": True}, {"id": "1.2", "done": False}, {"id": "1.3", "done": False}],
        "packages": [
            {"id": "WP-1", "tasks": ["1.1", "1.2"], "files": ["src/core.py"], "depends": []},
            {"id": "WP-2", "tasks": ["1.3"], "files": ["tests/test_core.py"], "depends": ["WP-1"]},
        ],
    },),
}

Checks = Callable[[Path, float], Tuple[bool, str]]
ContextFor = Callable[[str, Dict[str, Any]], str]

NEXT_ACTION = {
    "paused": "Dispatch {story} again after the usage limit resets.",
    "budget": "Raise the budget or make the unit smaller, then dispatch {story} again.",
    "violation": "Review what the run did before dispatching {story} again.",
    "failed": "Fix the cause shown above, then dispatch {story} again.",
}


class DispatchError(ValueError):
    pass


class LaneFallback(DispatchError):
    """Parallel lanes cannot start here, so nothing was dispatched. Not a failure: ``info`` names the next command."""

    def __init__(self, info: Dict[str, Any]):
        super().__init__(info["message"])
        self.info = info


@dataclass
class Settings:
    test_command: str
    token_budget: int = 200_000
    time_budget_seconds: int = 1800
    max_attempts: int = 2
    parallel: int = 2
    check_timeout_seconds: int = 900


@dataclass
class Outcome:
    unit: Dict[str, Any]
    run_id: str
    branch: str
    status: str = "failed"  # passed | failed | budget | violation | paused
    reason: str = ""
    attempts: int = 0
    tokens: int = 0
    seconds: float = 0.0
    files: List[str] = field(default_factory=list)
    log: List[str] = field(default_factory=list)
    diff: str = ""
    started_at: str = ""
    commit: str = ""
    agent: str = ""  # the adapter that did the latest work
    switches: List[Dict[str, str]] = field(default_factory=list)
    checks: List[Dict[str, Any]] = field(default_factory=list)
    builders: List[str] = field(default_factory=list)
    routes: List[Dict[str, Any]] = field(default_factory=list)


# ---- configuration -------------------------------------------------------------------------------

def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    """git with hooks and fsmonitor off, so nothing a run planted executes under the dispatcher."""
    return subprocess.run(["git", "-C", str(cwd), "-c", f"core.hooksPath={os.devnull}", "-c", "core.fsmonitor=false", *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


def _must(cwd: Path, *args: str) -> str:
    res = _git(cwd, *args)
    if res.returncode != 0:
        raise DispatchError(f"git {args[0]} failed: {(res.stderr or res.stdout).strip()[-400:]}")
    return res.stdout


def load_config(root: Path) -> Dict[str, Any]:
    path = root / CONFIG
    if path.is_symlink() or path.parent.is_symlink():
        raise DispatchError("dispatch configuration must be a local file")
    if not path.is_file():
        raise DispatchError(f'no agent adapters configured; create {CONFIG.as_posix()} like '
                            '{"default": "name", "adapters": {"name": {"argv": ["my-agent"]}}, "test_command": "pytest -q"}')
    if _git(root, "ls-files", "--error-unmatch", CONFIG.as_posix()).returncode == 0:
        raise DispatchError(f"{CONFIG.as_posix()} is tracked by git; a repository may not choose which commands run")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise DispatchError(f"{CONFIG.as_posix()} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise DispatchError(f"{CONFIG.as_posix()} must be a JSON object")
    return data


def require_lanes(root: Path, story: str, parallel: Optional[int] = None) -> None:
    """Fall back to one task at a time when a story with several packages cannot use lanes (DEV-340)."""
    try:
        packages = sm.read(root, story)["packages"]
    except (ValueError, OSError):
        return  # the dispatcher reports a missing spec itself
    if len(packages) < 2 or parallel == 1:
        return
    reason = wp.fallback_reason(root)
    config = load_config(root) if not reason and (root / CONFIG).is_file() else {}
    if not reason and not (config.get("adapters") or config.get("providers")):
        reason = "no agent is configured"
    if reason:
        raise LaneFallback(wp.run_sequentially(root, story, reason))


def adapter_from(config: Dict[str, Any], name: Optional[str] = None) -> aa.CommandAdapter | rd.RoutedDispatch:
    if "providers" in config or "routing" in config or "privacy" in config:
        try:
            return rd.RoutedDispatch(config, name)
        except (AttributeError, ValueError, TypeError, KeyError, OverflowError) as exc:
            raise DispatchError("invalid hybrid configuration or no eligible provider for this selection") from exc
    adapters = config.get("adapters") or {}
    name = name or config.get("default") or (next(iter(adapters)) if len(adapters) == 1 else "")
    if name not in adapters:
        raise DispatchError(f"unknown adapter '{name}'; configured: {', '.join(sorted(adapters)) or 'none'}")
    try:
        return aa.CommandAdapter(name, (adapters[name] or {}).get("argv") or [])
    except (aa.AdapterConfigError, AttributeError) as exc:
        raise DispatchError(str(exc)) from exc


def fallbacks_from(config: Dict[str, Any], primary: str) -> List[aa.CommandAdapter]:
    """The ``fallback`` adapters in the order listed, without the primary one or repeats."""
    names = config.get("fallback", [])
    if not isinstance(names, list) or not all(isinstance(n, str) and n for n in names):
        raise DispatchError("fallback must be a list of adapter names")
    return [adapter_from(config, n) for n in dict.fromkeys(names) if n != primary]


def settings_from(config: Dict[str, Any], test_command: str = "", parallel: Optional[int] = None) -> Settings:
    command = test_command or config.get("test_command") or ""
    if not command_argv(command):
        raise DispatchError("a test command is required (--test or test_command): a task is never done without a result")
    out = Settings(test_command=command)
    for key in ("token_budget", "time_budget_seconds", "max_attempts", "parallel", "check_timeout_seconds"):
        value = parallel if key == "parallel" and parallel is not None else config.get(key, getattr(out, key))
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise DispatchError(f"{key} must be a positive whole number")
        setattr(out, key, value)
    return out


# ---- units and protected paths -------------------------------------------------------------------

def units_of(spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Work packages, or (without any) the tasks one after another."""
    open_ids = [t["id"] for t in spec["tasks"] if not t["done"]]
    if not spec["packages"]:
        texts = {t["id"]: t["text"] for t in spec["tasks"]}
        return [{"id": f"T{tid}", "title": texts[tid], "files": [], "tasks": [tid],
                 "depends": [f"T{open_ids[i - 1]}"] if i else []} for i, tid in enumerate(open_ids)]
    known = {t["id"] for t in spec["tasks"]}
    for p in spec["packages"]:
        unknown = [t for t in p.get("tasks", []) if t not in known]
        if unknown:
            raise DispatchError(f"{p['id']} names unknown task(s): {', '.join(unknown)}")
    errors = wp.validate(spec["packages"])
    if errors:
        raise DispatchError("; ".join(errors))
    return spec["packages"]


def _digest(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _git_dir(root: Path) -> Path:
    raw = _must(root, "rev-parse", "--git-common-dir").strip()
    return (root / raw).resolve()


def _git_settings(git_dir: Path) -> Dict[str, str]:
    """Config, attributes and hooks. Read as plain files, before git runs anything they could configure."""
    files = [git_dir / "config", git_dir / "info" / "attributes"]
    hooks = git_dir / "hooks"
    files += sorted(hooks.iterdir()) if hooks.is_dir() else []
    return {str(f): _digest(f) for f in files if f.is_file()}


def _checkout_state(root: Path) -> Dict[str, str]:
    """What runs must leave alone: refs other than their own, the person's checkout and the local settings."""
    state: Dict[str, str] = {"HEAD": _must(root, "rev-parse", "HEAD").strip()}
    for line in _must(root, "for-each-ref", "--format=%(refname) %(objectname)").splitlines():
        name, _, sha = line.partition(" ")
        if not name.startswith("refs/heads/agtoosa/run/"):
            state[name] = sha
    for line in _must(root, "status", "--porcelain", "-uall").splitlines():
        rel = line[3:].split(" -> ")[-1].strip('"')
        if not rel.startswith(".agtoosa/"):
            state["file:" + rel] = line[:2] + _digest(root / rel)
    base = root / ".agtoosa"
    for f in [base / n for n in GUARDED_FILES] + [p for d in GUARDED_DIRS for p in sorted((base / d).rglob("*"))]:
        if f.is_file():
            state["local:" + f.relative_to(root).as_posix()] = _digest(f)
    return state


# ---- checks --------------------------------------------------------------------------------------

def _default_packets(root: Path) -> ContextFor:
    """The cited context pack for a story, compiled once from a fresh index."""
    from agtoosa.core.context_compiler import ContextCompiler
    from agtoosa.graph.store import GraphStore
    from agtoosa.parser import ParserEngine

    cache: Dict[str, str] = {}

    def packet(story: str, unit: Any) -> str:
        if story not in cache:
            store = GraphStore(root / ".agtoosa" / "graph.db")
            ParserEngine().index_workspace(root, store)
            cache[story] = ContextCompiler(store, root).compile_context(story) or ""
        return cache[story]

    return packet


def _draft_pr_text(root: Path, story: str, title: str, result: Dict[str, Any],
                   readiness_items: List[Dict[str, str]]) -> str:
    lines = [f"# {story}: {title}", "", f"Branch: `{result['branch']}`",
             "", "## Summary", f"- Runs: {len(result.get('runs', []))}",
             f"- Open tasks: {', '.join(result.get('open_tasks') or []) or 'none'}"]
    if result.get("not_dispatched"):
        lines.append(f"- Not dispatched: {', '.join(result['not_dispatched'])}")
    if result.get("runs"):
        lines += ["", "## Runs"]
        for run in result["runs"]:
            lines.append(f"- `{run.get('unit')}`: {run.get('status')} in {run.get('attempts', 0)} attempt(s), "
                         f"~{run.get('tokens', 0)} tokens, {run.get('seconds', 0)}s")
    lines += ["", "## Readiness"]
    if readiness_items:
        for item in readiness_items:
            lines.append(f"- {item.get('severity')}: {item.get('message')}")
    else:
        lines.append("- no blockers reported")
    lines += ["", "## Notes",
              "A person opens the pull request. Agtoosa did not push, merge into the checked-out branch, release or deploy anything."]
    return "\n".join(lines) + "\n"


def auto(root: Path, story: Optional[str] = None, adapter: Any = None, settings: Optional[Settings] = None,
         test_command: str = "", parallel: Optional[int] = None, agent: Optional[str] = None,
         context_for: Optional[ContextFor] = None, gate: Checks = architecture_gate,
         emit: Optional[Callable[[str], None]] = None, clock: Callable[[], float] = time.monotonic) -> Dict[str, Any]:
    """``agtoosa next auto``: dispatch an approved story, check readiness and draft the PR text.

    Stops at the story branch. It never pushes, merges into the checked-out branch, releases or deploys.
    """
    root = Path(root).resolve()
    if not story:
        from agtoosa.workflow import next_router, project_state
        decision = next_router.decide(root, project_state.open_store(root))
        if decision.story is None:
            raise DispatchError(decision.reason)
        story = decision.story.id
    path = bl.find_spec(root, story)
    signature = approvals.spec_signature(root, story, path)
    if signature.problem:
        raise DispatchError(signature.problem)
    approval = signature.check.to_dict()
    if emit:
        emit(f"Approval: {signature.notice}" if signature.notice else
             f"Approval: {story} approved by {approval.get('approver') or 'unknown'} "
             f"(made by {approval.get('made_by') or 'unknown'})")
    fallbacks = []
    if settings is None:
        require_lanes(root, story, parallel)
        config = load_config(root)
        if adapter is None:
            adapter = adapter_from(config, agent)
            fallbacks = fallbacks_from(config, adapter.name)
        settings = settings_from(config, test_command, parallel)
    if adapter is None:
        raise DispatchError("an adapter is required when settings are passed")
    dispatcher = Dispatcher(root, story, adapter, settings, context_for=context_for or _default_packets(root),
                            gate=gate, clock=clock, fallbacks=fallbacks)
    result = dispatcher.run()
    from agtoosa.workflow import ship_phase
    tree = dispatcher.story_tree if dispatcher.story_tree.exists() else None
    if tree is not None:
        # Approvals, evidence and checkpoints are local state in the checkout; copy this story's
        # records next to the story branch so readiness checks the ticked branch spec.
        for sub in ("approvals", "evidence", "checkpoints"):
            source = root / ".agtoosa" / sub
            if not source.is_dir():
                continue
            for record in sorted(source.glob(f"{story}*")):
                target = tree / ".agtoosa" / sub / record.name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(record, target)
        readiness_items = ship_phase.readiness(tree, story)
    else:
        readiness_items = ship_phase.readiness(root, story)
    title = story
    m = re.search(r"^# DEV-\d+[a-z]?: (.+)$", path.read_text(encoding="utf-8"), re.MULTILINE)
    if m:
        title = m.group(1).strip()
    draft_text = _draft_pr_text(root, story, title, result, readiness_items)
    draft_path = root / RUNS / f"{story}-pr.md"
    draft_path.parent.mkdir(parents=True, exist_ok=True)
    draft_path.write_text(draft_text, encoding="utf-8")
    critical = [i for i in readiness_items if i.get("severity") == "critical"]
    result.update({
        "approval": approval,
        "readiness": readiness_items,
        "ready": not critical,
        "draft_pr": draft_path.relative_to(root).as_posix(),
        "draft_pr_text": draft_text,
        "stopped_at": result["branch"],
        "pushed": False,
        "merged": False,
        "released": False,
        "deployed": False,
    })
    return result


# ---- recovery ------------------------------------------------------------------------------------

def _decision_card(root: Path, story: str, stopped: List[Dict[str, Any]]) -> None:
    path = root / PM_DIR / "pending" / f"dispatch-{story}.json"
    if not stopped:
        path.unlink(missing_ok=True)
        return
    why = "; ".join(f"{r['unit']} {r['status']}: {r['summary'].splitlines()[0]}" for r in stopped)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"action": "dispatch", "target": story, "question": f"{story} stopped. {why[:400]}",
                                "options": ["Dispatch again", "Take over by hand"]}, indent=1) + "\n", encoding="utf-8")


def _recover_locked(root: Path, reclaimed: str) -> Dict[str, Any]:
    """Recovery proper, for a caller that holds the lock."""
    recovery = dr.Recovery(root, _git, lambda: _git_settings(_git_dir(root)), wp.LANES)
    report = recovery.run()
    if recovery.records:  # the card first: a crash after it repeats recovery, which writes it again
        _decision_card(root, report["story"], [{"unit": i["entry"]["unit"]["id"], "status": "interrupted",
                                                "summary": i["summary"]} for i in recovery.records])
    for item in recovery.records:
        record = dr.write_interrupted(root, item)
        report["recovered"].append(f"{record['unit']}: closed run {record['id']} as interrupted; "
                                   f"diff {record['diff']}, note {record['handoff']}")
    recovery.settle()
    if reclaimed:
        report["recovered"].insert(0, reclaimed)
    return report


def recover(root: Path) -> Dict[str, Any]:
    """``--recover``: clean up after a dead dispatch and do nothing else (DEV-294)."""
    root = root.resolve()
    lock = dr.DispatchLock(root)
    try:
        lock.take()
        try:
            return _recover_locked(root, lock.reclaimed)
        finally:
            lock.release()
    except dr.RecoveryError as exc:
        raise DispatchError(str(exc)) from exc


# ---- the dispatcher ------------------------------------------------------------------------------

class Dispatcher:
    def __init__(self, root: Path, story: str, adapter: Any, settings: Settings,
                 context_for: Optional[ContextFor] = None, gate: Checks = architecture_gate,
                 clock: Callable[[], float] = time.monotonic, fallbacks: Optional[List[Any]] = None):
        self.root, self.story, self.adapter, self.settings = root.resolve(), story, adapter, settings
        self.adapters = [adapter] + list(fallbacks or [])
        self.context_for, self.gate, self.clock = context_for, gate, clock
        self.story_branch = f"agtoosa/story/{story}"
        self.story_tree = self.root / wp.LANES / f"{story.lower()}-story"
        self.states: Dict[str, str] = {}
        self.serial_reasons: List[str] = []
        self.run_state: Optional[dr.RunState] = None
        self.recovery: Dict[str, Any] = {"story": "", "recovered": [], "refused": []}
        self.stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S%f")

    # -- set up ----------------------------------------------------------------------------------

    def _preflight(self) -> Dict[str, Any]:
        reason = wp.can_use_worktrees(self.root)
        if reason:
            raise DispatchError(f"dispatch needs git worktrees: {reason}")
        if rq.status(self.root)["paused"]:
            raise DispatchError("the run queue is paused by a usage limit; try again after it resets")
        path = bl.find_spec(self.root, self.story)
        status = bl.status_of(path.read_text(encoding="utf-8"))
        if not bl.is_ready(status):
            raise DispatchError(f"{self.story} is '{status or 'unmarked'}', not build-ready; run 'agtoosa spec approve {self.story}'")
        signature = approvals.spec_signature(self.root, self.story, path)
        if signature.problem:
            raise DispatchError(signature.problem)
        try:
            policy = pol.load(self.root)
        except pol.PolicyError as exc:
            raise DispatchError(f"policy.yml is invalid: {exc}") from exc
        if policy is not None and policy.refuse_agent and (signature.check.record or {}).get("made_by") == "agent":
            raise DispatchError(f"{self.story} approval was made by an agent and the policy refuses agent-made "
                                "approvals (approvals.refuse_agent)")
        rel = path.relative_to(self.root).as_posix()
        if _git(self.root, "ls-files", "--error-unmatch", rel).returncode or _git(self.root, "status", "--porcelain", "--", rel).stdout.strip():
            raise DispatchError(f"commit {rel} first: runs start from committed files")
        return self._open_story_tree(rel)

    def _open_story_tree(self, rel: str) -> Dict[str, Any]:
        if not self.story_tree.exists():
            self.story_tree.parent.mkdir(parents=True, exist_ok=True)
            _git(self.root, "worktree", "prune")
            exists = _git(self.root, "rev-parse", "--verify", "--quiet", f"refs/heads/{self.story_branch}").returncode == 0
            args = [str(self.story_tree), self.story_branch] if exists else ["-b", self.story_branch, str(self.story_tree), "HEAD"]
            _must(self.root, "worktree", "add", *args)
        if _git(self.story_tree, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != self.story_branch:
            raise DispatchError(f"{self.story_tree} is not on {self.story_branch}")
        if _git(self.story_tree, "status", "--porcelain", "--untracked-files=no").stdout.strip():
            raise DispatchError(f"{self.story_tree} has uncommitted changes; commit or discard them first")
        branch_spec = self.story_tree / rel
        if not branch_spec.is_file() or approvals.content_digest(branch_spec) != approvals.content_digest(self.root / rel):
            raise DispatchError(f"the spec on {self.story_branch} differs from the one here; merge or delete that branch")
        return sm.read(self.story_tree, self.story)

    def _merged_units(self) -> List[str]:
        log = _git(self.story_tree, "log", "--format=%(trailers:key=Agtoosa-Unit,valueonly)", "HEAD").stdout.split()
        return [entry.split(":", 1)[1] for entry in log if entry.startswith(self.story + ":")]

    def _merged_builders(self) -> set[str]:
        # First parent excludes agent-side commits. Keep identities on the story
        # branch even when journals have been rotated or this invocation is a no-op.
        lines = _must(self.story_tree, "log", "--first-parent", "--merges",
                      "--format=%(trailers:key=Agtoosa-Builders,valueonly)", "HEAD")
        builders = set()
        for line in lines.splitlines():
            if line.startswith(self.story + ":"):
                builders.update(json.loads(line.partition(":")[2]))
        return builders

    # -- live state ------------------------------------------------------------------------------

    def _set_state(self, unit: str, state: str) -> None:
        self.states[unit] = state
        path = self.root / ACTIVE
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"active.{unit}.tmp")
        tmp.write_text(json.dumps({"story": self.story, "pid": os.getpid(), "runs": dict(self.states)}) + "\n", encoding="utf-8")
        replace_when_free(tmp, path)
        ls.record(self.root, {"tool_name": "Task"})

    def _tracking(self, unit: str):
        """Note the process groups started for ``unit`` so a later dispatch can stop them."""
        return aa.watching_spawns(lambda pgid, running: self.run_state and self.run_state.track_group(unit, pgid, running))

    def _run_id(self, unit: Dict[str, Any]) -> str:
        return f"{self.story}-{unit['id']}-{self.stamp}"

    # -- one unit --------------------------------------------------------------------------------

    def _lane(self, unit: Dict[str, Any]) -> Tuple[Path, str]:
        name = wp.lane_name(self.story, unit["id"])
        path, branch = self.root / wp.LANES / name, f"agtoosa/run/{name}"
        if path.exists():  # an earlier dispatch's lane; its diff is saved under .agtoosa/runs
            _git(self.root, "worktree", "remove", "--force", str(path))
            shutil.rmtree(path, ignore_errors=True)
        _git(self.root, "worktree", "prune")
        _must(self.root, "worktree", "add", "-B", branch, str(path), self.story_branch)
        return path, branch

    def _prompt(self, unit: Dict[str, Any], spec: Dict[str, Any], packet: str, feedback: str,
                note: str = "", same_tree: bool = False) -> str:
        tasks = {t["id"]: t["text"] for t in spec["tasks"]}
        lines = [f"# {self.story} {unit['id']}: {unit['title']}", "", "## Do"]
        lines += [f"- Task {t}: {tasks[t]}" for t in unit.get("tasks", [])] or [f"- {unit['title']}"]
        lines += ["", "## Acceptance criteria"] + [f"- {a['id']}: {a['text']}" for a in spec["acs"]]
        lines += ["", "## Rules",
                  "- Work only in this directory. Do not push, merge, switch branches or commit to other branches.",
                  "- Do not edit specs, the plan, .agtoosa/ or agent instruction files.",
                  f"- Your work is accepted only if `{self.settings.test_command}` and the architecture gate pass."]
        if unit["files"]:
            lines.append(f"- Change only: {', '.join(unit['files'])} (and tests/).")
        if packet:
            lines += ["", "## Context", packet]
        if note:
            where = ("Its changes are already in this directory; continue from them." if same_tree
                     else "Its changes are not in this directory; start from the files you see.")
            lines += ["", "## Handoff note from an earlier run", where,
                      quote_for_prompt("handoff-note", note, limit=ho.NOTE_LIMIT, origin="an earlier run")]
        if feedback:
            lines += ["", "## The previous attempt failed", feedback]
        return "\n".join(lines) + "\n"

    def _guarded_unit(self, unit: Dict[str, Any], spec: Dict[str, Any], lane: Path, branch: str, packet: str,
                      git_settings: Dict[str, str], note: str = "") -> Outcome:
        """One broken run must not lose the records of the others."""
        out = Outcome(unit, self._run_id(unit), branch, agent=self.adapter.name,
                      started_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
        try:
            with self._tracking(unit["id"]):
                self._run_unit(out, spec, lane, packet, git_settings, note)
        except Exception as exc:  # noqa: BLE001 - adapters are third-party code
            out.status, out.attempts = "failed", max(out.attempts, 1)
            out.reason = redact_secrets(f"{type(exc).__name__}: {exc}")[:600]
        return out

    def _run_unit(self, out: Outcome, spec: Dict[str, Any], lane: Path, packet: str,
                  git_settings: Dict[str, str], note: str) -> None:
        cfg, unit, branch = self.settings, out.unit, out.branch
        base = _must(lane, "rev-parse", "HEAD").strip()
        link = _digest(lane / ".git")
        feedback, same_tree = "", False
        waiting = list(self.adapters)
        adapter = waiting.pop(0)
        routing = self.adapter if isinstance(self.adapter, rd.RoutedDispatch) else None
        excluded = []
        failures = 0  # only legacy adapters get a free switch on usage limits
        while failures < cfg.max_attempts:
            left_tokens, left_seconds = cfg.token_budget - out.tokens, cfg.time_budget_seconds - out.seconds
            prompt = self._prompt(unit, spec, packet, feedback, note, same_tree)
            if left_seconds <= 0 or aa.estimate_tokens(prompt) >= left_tokens:
                out.status, out.reason = "budget", "no time budget left" if left_seconds <= 0 else "the prompt does not fit the token budget"
                return
            if routing:
                try:
                    selected = routing.reserve(unit, prompt, left_tokens, left_seconds, excluded)
                except ValueError as exc:
                    if not excluded:
                        out.status = "budget" if "limit" in str(exc) else "failed"
                        out.reason = redact_secrets(str(exc))[:600]
                    return
                if adapter is not routing and selected.name != adapter.name:
                    self._switch(out, spec, adapter, selected)
                adapter = selected
                out.agent = adapter.name
                out.builders.append(adapter.identity)
                out.routes.append({"agent": adapter.name, "identity": adapter.identity,
                                   "reason": redact_secrets(adapter.ticket.reason),
                                   "tokens": adapter.ticket.tokens, "seconds": adapter.ticket.seconds,
                                   "reserved_spend": adapter.ticket.spend})
            out.builders.append(adapter.name)
            out.attempts += 1
            attempt = out.attempts
            self._progress(out)
            self._set_state(unit["id"], f"running attempt {attempt}")
            started = self.clock()
            overrun = False
            try:
                result = adapter.run(aa.AgentRequest(out.run_id, self.story, unit["id"], attempt, prompt, lane,
                                                     left_tokens, left_seconds))
            except RoutingError:
                if not routing:
                    raise
                overrun = True
                result = aa.AgentResult(1, "attempt exceeded reservation", adapter.ticket.tokens)
            spent = self.clock() - started
            out.seconds += spent
            out.tokens += result.tokens_used if result.tokens_used is not None else aa.estimate_tokens(prompt, result.output)
            out.log.append(f"== attempt {attempt}: {adapter.name} exit {result.exit_code}\n{_tail(result.output, 40)}")
            self._progress(out)

            # Guard first: nothing below may run git against settings or a link the run rewrote.
            if _digest(lane / ".git") != link or _git_settings(_git_dir(self.root)) != git_settings:
                out.status, out.reason = "violation", "the run changed git settings or hooks"
                return
            if _git(lane, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != branch:
                out.status, out.reason = "violation", "the run switched branches"
                return
            refused = self._collect(lane, base, out, unit["files"])
            if refused:
                out.status, out.reason = "violation", "; ".join(refused[:5])
                return
            if overrun:
                out.status, out.reason = "budget", "attempt exceeded reservation"
                return
            if result.timed_out or spent > left_seconds:
                out.status, out.reason = "budget", "time budget used up"
                return
            if out.tokens > cfg.token_budget:
                out.status, out.reason = "budget", f"token budget used up ({out.tokens} of {cfg.token_budget})"
                return
            if result.exit_code != 0:
                if rq.is_limit_error(result.output):
                    out.status, out.reason = "paused", "the agent hit a usage limit"
                    if routing:
                        if routing.override or attempt >= cfg.max_attempts:
                            return
                        excluded.append(adapter.name)
                        note, same_tree = self._note(out, spec), True
                        ho.save_note(self.root, out.run_id, note)
                        failures += 1
                        continue
                    if not waiting:
                        if len(self.adapters) > 1:
                            names = ", ".join(a.name for a in self.adapters)
                            out.reason = f"every listed agent hit a usage limit ({names})"
                        return
                    adapter = self._switch(out, spec, adapter, waiting.pop(0))
                    note, same_tree = self._note(out, spec), True
                    ho.save_note(self.root, out.run_id, note)
                    continue
                failures += 1
                feedback = out.reason = f"agent exited {result.exit_code}\n{_tail(result.output)}"
                continue
            if not out.files:
                failures += 1
                feedback = out.reason = "the run changed no files"
                continue
            self._set_state(unit["id"], "checking")
            staged = _must(lane, "write-tree").strip()
            ok, detail = self._checks(lane, out, "run")
            if not ok:
                failures += 1
                feedback = out.reason = detail
                continue
            # The tests ran the new code: commit only what was judged, under unchanged settings.
            if _digest(lane / ".git") != link or _git_settings(_git_dir(self.root)) != git_settings \
                    or _must(lane, "write-tree").strip() != staged:
                out.status, out.reason = "violation", "the tests changed git settings or the staged files"
                return
            _must(lane, "commit", "--no-verify", "-m", f"{self.story}: {unit['title']}"[:72])
            out.commit = _must(lane, "rev-parse", "HEAD").strip()
            out.status, out.reason = "passed", ""
            return
        out.status = "failed"

    def _progress(self, out: Outcome) -> None:
        """Keep what a run has used so far where Studio and recovery can read it."""
        if self.run_state:
            self.run_state.progress(out.unit["id"], agent=out.agent, attempts=out.attempts, tokens=out.tokens)

    def _switch(self, out: Outcome, spec: Dict[str, Any], old: Any, new: Any) -> Any:
        """Record the move to the next adapter before it runs, so that a crash does not lose it."""
        switch = {"from": old.name, "to": new.name, "reason": out.reason,
                  "at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
        out.switches.append(switch)
        out.agent = new.name
        out.log.append(f"== switch {old.name} -> {new.name}: {out.reason}")
        if self.run_state:
            self.run_state.switch(out.unit["id"], switch)
        return new

    def _note(self, out: Outcome, spec: Dict[str, Any]) -> str:
        """The handoff note for ``out`` as it stands."""
        tasks = {t["id"]: t for t in spec["tasks"]}
        unproven = [f"Task {t} is not ticked: {tasks[t]['text']}" for t in out.unit.get("tasks", []) if not tasks[t]["done"]]
        unproven.append("No acceptance criterion is proven by this run.")
        checks = "\n".join(e for e in out.log if e.startswith(("== tests", "== gate")))
        saved = [f"Diff: {(RUNS / f'{out.run_id}.diff').as_posix()}", f"Log: {(RUNS / f'{out.run_id}.log').as_posix()}"]
        saved += [f"Switched {s['from']} -> {s['to']}: {s['reason']}" for s in out.switches]
        return ho.run_note(self.story, out.unit, out.run_id, f"{out.status}: {out.reason}", spec["acs"], unproven,
                           out.files, checks, NEXT_ACTION.get(out.status, NEXT_ACTION["failed"]).format(story=self.story), saved)

    def _collect(self, lane: Path, base: str, out: Outcome, owned: List[str]) -> List[str]:
        """Stage everything the run did on top of ``base`` (its own commits included) and judge the paths."""
        _must(lane, "reset", "-q", "--soft", base)
        _git(lane, "clean", "-ffdxq", "--", ".agtoosa")  # local state is never part of a result
        _must(lane, "add", "-A", "--", ".")
        out.files = [p for p in _must(lane, "diff", "--cached", "--name-only", "--no-renames", "-z", base).split("\0") if p]
        out.diff = _git(lane, "diff", "--cached", base).stdout
        refused = refused_paths(out.files, owned)
        refused += [f"{p} is a symbolic link" for p in out.files if (lane / p).is_symlink()]
        return refused

    def _checks(self, tree: Path, out: Outcome, stage: str) -> Tuple[bool, str]:
        """Run the test command and the gate in ``tree``. ``stage`` says whether it is the run's own or merged work."""
        log = out.log

        def judged(name: str, passed: bool) -> None:
            out.checks.append({"name": name, "ok": passed, "stage": stage, "attempt": out.attempts})

        _local_settings(self.root, tree)
        timeout = self.settings.check_timeout_seconds
        code, output, timed_out = aa.bounded_run(command_argv(self.settings.test_command), tree, _check_env(), timeout)
        log.append(f"== tests exit {code}\n{_tail(output, 40)}")
        judged("tests", code == 0 and not timed_out)
        if code != 0 or timed_out:
            return False, f"tests are red (exit {code})\n{_tail(output)}"
        ok, detail = self.gate(tree, timeout)
        judged("gate", ok)
        log.append(f"== gate {'passed' if ok else 'failed'}\n{detail}")
        return ok, "" if ok else detail

    # -- integration -----------------------------------------------------------------------------

    def _integrate(self, out: Outcome, spec: Dict[str, Any], done_units: List[str],
                   units: List[Dict[str, Any]]) -> List[str]:
        """Merge an accepted lane into the story branch, check the combined tree, then tick and commit."""
        unit = out.unit
        head = _must(self.story_tree, "rev-parse", "HEAD").strip()

        def undo(reason: str) -> List[str]:
            _git(self.story_tree, "merge", "--abort")
            _must(self.story_tree, "reset", "-q", "--hard", head)
            self.run_state.integration(None)
            out.status, out.reason = "failed", reason
            return []

        self.run_state.integration({"unit": unit["id"], "tree": self.story_tree.relative_to(self.root).as_posix(),
                                    "commit": out.commit, "docs": {}})
        if _git(self.story_tree, "merge", "--no-ff", "--no-commit", out.commit).returncode != 0:
            return undo("merging into the story branch conflicted")
        self.run_state.integration_note("merged", _must(self.story_tree, "write-tree").strip())
        with self._tracking(unit["id"]):
            ok, detail = self._checks(self.story_tree, out, "merged")
        if not ok:
            return undo("checks failed after merging with earlier work\n" + detail)

        complete = set(done_units) | {unit["id"]}
        open_ids = {t["id"] for t in spec["tasks"] if not t["done"]}
        ticked = [t for t in unit.get("tasks", []) if t in open_ids
                  and all(u["id"] in complete for u in units if t in u.get("tasks", []))]
        path = bl.find_spec(self.story_tree, self.story)
        text = path.read_text(encoding="utf-8")
        for task in ticked:
            command = redact_secrets(" ".join(self.settings.test_command.split())).replace("`", "'")
            line = (f"- {datetime.date.today().isoformat()} Task {task}: `{command}` and the architecture gate passed "
                    f"(run {out.run_id}, agent {out.agent})")
            text = bl.tick_task(text, f"Task {task}", line)
        touched = [path.relative_to(self.story_tree).as_posix()]
        docs = {touched[0]: hashlib.sha256(text.encode("utf-8")).hexdigest()}
        self.run_state.integration_note("docs", docs)  # recorded before writing, so recovery knows its own edits
        path.write_text(text, encoding="utf-8")
        plan = self.story_tree / "docs" / "Master-Plan.md"
        if ticked and plan.is_file():
            total = len(spec["tasks"])
            done = sum(1 for t in spec["tasks"] if t["done"]) + len(ticked)
            progress = bl.plan_progress(plan.read_text(encoding="utf-8"), self.story, done, total)
            docs["docs/Master-Plan.md"] = hashlib.sha256(progress.encode("utf-8")).hexdigest()
            self.run_state.integration_note("docs", docs)
            plan.write_text(progress, encoding="utf-8")
            touched.append("docs/Master-Plan.md")
        _must(self.story_tree, "add", "--", *touched)
        trailer = f"Agtoosa-Unit: {self.story}:{unit['id']}"
        trailer += f"\nAgtoosa-Builders: {self.story}:{json.dumps(sorted(set(out.builders)))}"
        res = _git(self.story_tree, "commit", "--no-verify", "-m", f"{self.story}: {unit['title']}"[:72], "-m", trailer)
        if res.returncode != 0:
            return undo("git commit failed: " + (res.stderr or res.stdout).strip()[-300:])
        self.run_state.integration(None)
        for task in spec["tasks"]:
            task["done"] = task["done"] or task["id"] in ticked
        return ticked

    # -- records ---------------------------------------------------------------------------------

    def _record(self, out: Outcome, spec: Dict[str, Any], ticked: List[str], packet: str = "") -> Dict[str, Any]:
        runs = self.root / RUNS
        runs.mkdir(parents=True, exist_ok=True)
        (runs / f"{out.run_id}.diff").write_text(redact_secrets(out.diff), encoding="utf-8")
        (runs / f"{out.run_id}.log").write_text(redact_secrets("\n".join(out.log)) + "\n", encoding="utf-8")
        tasks = out.unit.get("tasks", [])
        record = {
            "id": out.run_id, "agent": out.agent, "status": out.status, "started_at": out.started_at,
            "summary": redact_secrets(out.reason or "tests and gate passed")[:600], "stories": [self.story],
            "tasks": [f"task:{self.story}:Task_{t}" for t in tasks], "ticked": ticked, "files": out.files,
            "tests": [f for f in out.files if f.startswith("tests/")], "unit": out.unit["id"], "branch": out.branch,
            "attempts": out.attempts, "tokens": out.tokens, "seconds": round(out.seconds, 1),
            "diff": (RUNS / f"{out.run_id}.diff").as_posix(), "log": (RUNS / f"{out.run_id}.log").as_posix(),
        }
        if out.checks:
            record["checks"] = out.checks
        if out.routes:
            record["routes"] = out.routes
        if out.switches:
            record["switches"] = out.switches
        if out.status != "passed":
            record["handoff"] = ho.save_note(self.root, out.run_id, self._note(out, spec)).as_posix()
        with (self.root / JOURNAL).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
        ledger = self.root / ".agtoosa" / "evidence" / f"{self.story}.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with ledger.open("a", encoding="utf-8") as fh:  # no "criterion": a run record is never acceptance proof
            for task in tasks or [""]:
                fh.write(json.dumps({"kind": "agent_run", "task": task, "run": out.run_id, "status": out.status,
                                     "ticked": task in ticked, "at": out.started_at}, sort_keys=True) + "\n")
        if out.status == "passed":
            pack_files = rm.pack_files_from_pack(packet) if packet else None
            commit = out.commit
            try:
                if self.story_tree.exists():
                    commit = _git(self.story_tree, "rev-parse", "--short", "HEAD").stdout.strip() or commit
            except Exception:
                pass
            labels = [f"Task {t}" for t in ticked] or [str(out.unit["id"])]
            for label in labels:
                rm.record_task(
                    self.root, self.story, label, duration_seconds=out.seconds, model_tokens=out.tokens,
                    changed_files=out.files, pack_files=pack_files, commit=commit, source="dispatch",
                )
        return record

    # -- the loop --------------------------------------------------------------------------------

    def run(self) -> Dict[str, Any]:
        lock = dr.DispatchLock(self.root)
        try:
            lock.take()
        except dr.RecoveryError as exc:
            raise DispatchError(str(exc)) from exc
        try:
            try:
                self.recovery = _recover_locked(self.root, lock.reclaimed)
            except dr.RecoveryError as exc:
                raise DispatchError(str(exc)) from exc
            if self.recovery["refused"]:
                raise DispatchError("recovery of an earlier dispatch is incomplete: "
                                    + "; ".join(self.recovery["refused"] + self.recovery["recovered"]))
            try:
                result = self._run_locked()
            except DispatchError as exc:
                if self.recovery["recovered"]:
                    raise DispatchError(f"{exc} (first recovered: {'; '.join(self.recovery['recovered'])})") from exc
                raise
            result["recovered"] = self.recovery["recovered"]
            return result
        finally:
            (self.root / ACTIVE).unlink(missing_ok=True)
            if self.run_state:
                self.run_state.finish()
            lock.release()

    def _run_locked(self) -> Dict[str, Any]:
        spec = self._preflight()
        units = units_of(spec)
        done_units = self._merged_units()
        builders = self._merged_builders() if done_units else set()
        done_tasks = {t["id"] for t in spec["tasks"] if t["done"]}
        pending = [u for u in units if u["id"] not in done_units
                   and not (u.get("tasks") and set(u["tasks"]) <= done_tasks)]
        satisfied = {u["id"] for u in units} - {u["id"] for u in pending}
        records: List[Dict[str, Any]] = []
        halted = False
        graph = wp.graph_snapshot(self.root)
        while pending and not halted:
            ready_all = [u for u in pending if set(u["depends"]) <= satisfied]
            ready = self._ready_batch(ready_all, graph)
            if not ready:
                break
            lanes = [self._lane(u) for u in ready]  # git bookkeeping stays on one thread
            packets = [self.context_for(self.story, u) if self.context_for else "" for u in ready]
            notes = [ho.latest_note(self.root, self.story, u["id"]) for u in ready]
            git_settings = _git_settings(_git_dir(self.root))
            self.run_state = self.run_state or dr.RunState(self.root, self.story, self.adapter.name, git_settings)
            self.run_state.data["git_settings"] = git_settings
            self.run_state.data["acceptance"] = spec["acs"]
            for unit, (lane, branch) in zip(ready, lanes):  # recorded as started before its agent runs
                self.run_state.open_unit(unit, self._run_id(unit), branch, lane.relative_to(self.root).as_posix(),
                                         _must(lane, "rev-parse", "HEAD").strip(), _digest(lane / ".git"))
            before = _checkout_state(self.root)
            with ThreadPoolExecutor(max_workers=len(ready)) as pool:
                outcomes = list(pool.map(lambda job: self._guarded_unit(job[0], spec, job[1][0], job[1][1], job[2], git_settings,
                                                                        job[3]),
                                         zip(ready, lanes, packets, notes)))
            # Settings are compared first so that no git command reads ones a run rewrote.
            if _git_settings(_git_dir(self.root)) != git_settings:
                moved = ["git settings or hooks"]
            else:
                after = _checkout_state(self.root)
                moved = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
            if moved:
                for out in outcomes:
                    out.status, out.reason = "violation", "changed outside the run's worktree: " + ", ".join(moved[:5])
            for out, (lane, _), packet in zip(outcomes, lanes, packets):
                builders.update(out.builders)
                ticked: List[str] = []
                if out.status == "passed":
                    ticked = self._integrate(out, spec, done_units, units)
                if out.status == "passed":
                    done_units.append(out.unit["id"])
                    satisfied.add(out.unit["id"])
                    _git(self.root, "worktree", "remove", "--force", str(lane))
                halted = halted or out.status in ("violation", "paused")
                self._set_state(out.unit["id"], out.status)
                records.append(self._record(out, spec, ticked, packet))
                self.run_state.close_unit(out.unit["id"])
                pending = [u for u in pending if u["id"] != out.unit["id"]]
        stopped = [r for r in records if r["status"] != "passed"]
        _decision_card(self.root, self.story, stopped)
        blocked = [u["id"] for u in pending]
        open_tasks = [t["id"] for t in spec["tasks"] if not t["done"]]
        return {"story": self.story, "branch": self.story_branch, "runs": records, "not_dispatched": blocked,
                "open_tasks": open_tasks, "needs_human": bool(stopped or blocked),
                "serial_reasons": list(self.serial_reasons), "builders": sorted(builders)}

    def _ready_batch(self, ready: List[Dict[str, Any]], graph: Optional[tuple]) -> List[Dict[str, Any]]:
        limit = max(1, self.settings.parallel)
        if not ready or limit == 1 or len(ready) == 1:
            return ready[:limit]
        if graph is None:
            return ready[:limit]
        nodes, edges = graph
        scopes = {u["id"]: wp.package_scope(u, nodes, edges) for u in ready}
        batch: List[Dict[str, Any]] = []
        for unit in ready:
            if len(batch) >= limit:
                break
            if not batch:
                batch.append(unit)
                continue
            reason = ""
            for chosen in batch:
                reason = wp.conflict_reason(chosen["id"], unit["id"], scopes)
                if reason:
                    break
            if reason:
                if reason not in self.serial_reasons:
                    self.serial_reasons.append(reason)
                continue
            batch.append(unit)
        return batch
