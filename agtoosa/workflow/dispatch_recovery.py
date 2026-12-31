"""Tell a dead dispatch from a live one and clean up after the dead one (DEV-294).

Two files carry what a later dispatch needs. ``.agtoosa/dispatch.lock/owner.json`` names the process that holds the
lock: pid, start identity, host and a heartbeat. ``.agtoosa/runs/state.json`` lists the units that have started and
have no final record yet, their process groups, and the integration in progress. The state file is removed when a
dispatch finishes, so finding one means a dispatch died and recovery has work to do.

Recovery never discards a change unless the dead run recorded producing exactly that content. Process groups are
stopped before any lane is touched. A process that starts its own session leaves its group and is not tracked.
"""

import contextlib
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows: the lock directory alone arbitrates
    fcntl = None  # type: ignore[assignment]

from agtoosa.core.local_process import replace_when_free
from agtoosa.core.security import is_sensitive_filename, redact_secrets
from agtoosa.workflow import handoff as ho

LOCK = Path(".agtoosa") / "dispatch.lock"
GUARD = Path(".agtoosa") / "dispatch.guard"
RUNS = Path(".agtoosa") / "runs"
STATE = RUNS / "state.json"
OWNER = "owner.json"
HEARTBEAT_SECONDS = 5.0
STOP_WAIT_SECONDS = 10.0
RUN_ID = re.compile(r"^DEV-\d+[a-z]?-[A-Za-z0-9._-]+$")


class RecoveryError(ValueError):
    pass


# ---- process identity ----------------------------------------------------------------------------

def _stat_fields(pid: int) -> Optional[List[str]]:
    """``/proc/<pid>/stat`` after the command name: state first, process group third, start time twentieth."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace").rsplit(")", 1)[1].split()
    except (OSError, IndexError):
        return None


def _command_output(argv: List[str]) -> str:
    try:
        env = dict(os.environ, LC_ALL="C", TZ="UTC")
        return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10, env=env).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def boot_id() -> str:
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    except OSError:
        found = re.search(r"sec = (\d+)", _command_output(["sysctl", "-n", "kern.boottime"]))
        return found.group(1) if found else ""


def start_identity(pid: int) -> str:
    """What tells this process from a later one with the same pid; empty when it cannot be read."""
    if os.path.isdir("/proc/self"):
        fields = _stat_fields(pid)
        return fields[19] if fields and len(fields) > 19 else ""
    return _command_output(["ps", "-o", "lstart=", "-p", str(pid)]) if os.name == "posix" else ""


def owner_gone(pid: int, identity: str, boot: str) -> bool:
    """True only when the recorded process certainly no longer runs on this host."""
    if os.name != "posix":
        return False  # signalling a pid to test it would end it here
    current = boot_id()
    if boot and current and boot != current:
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except OSError:
        pass
    fields = _stat_fields(pid)
    if fields and fields[0] == "Z":
        return True
    now = start_identity(pid)
    return bool(identity and now and now != identity)


def group_running(pgid: int) -> bool:
    """Whether a process group still has a member that can run (zombies cannot)."""
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    if not os.path.isdir("/proc/self"):
        return True
    for name in os.listdir("/proc"):
        if name.isdigit():
            fields = _stat_fields(int(name))
            if fields and len(fields) > 2 and fields[2] == str(pgid) and fields[0] not in ("Z", "X"):
                return True
    return False


def stop_group(group: Dict[str, Any], boot: str) -> Optional[bool]:
    """Kill a recorded group. True: killed; None: it was already gone; False: it could not be confirmed stopped."""
    pgid, identity = group.get("pgid"), group.get("start") or ""
    if not isinstance(pgid, int) or pgid <= 1 or not hasattr(os, "killpg") or pgid == os.getpgrp():
        return False
    current = boot_id()
    if boot and current and boot != current:
        return None
    now = start_identity(pgid)
    if identity and now and now != identity:
        return None  # the id was reused, which the system only allows once the old group is empty
    if not group_running(pgid):
        return None
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        return None
    except OSError:
        return False
    deadline = time.monotonic() + STOP_WAIT_SECONDS
    while group_running(pgid):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.05)
    return True


# ---- the lock ------------------------------------------------------------------------------------

def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _replace_json(path: Path, data: Dict[str, Any]) -> None:
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, sort_keys=True)
        fh.flush()
        os.fsync(fh.fileno())
    replace_when_free(tmp, path)


@contextlib.contextmanager
def _guarded(root: Path) -> Iterator[None]:
    """One process at a time inspects and reclaims the lock. The system drops this guard when its holder dies."""
    (root / GUARD).parent.mkdir(parents=True, exist_ok=True)
    with (root / GUARD).open("a", encoding="utf-8") as fh:
        if fcntl is not None:
            fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def _holder(owner: Dict[str, Any]) -> str:
    return (f"process {owner.get('pid')} on {owner.get('host')} "
            f"(started {owner.get('started_at')}, last heartbeat {owner.get('heartbeat')})")


class DispatchLock:
    """The dispatch lock with a named owner and a heartbeat. A dead owner's lock is reclaimed."""

    def __init__(self, root: Path, heartbeat_seconds: float = HEARTBEAT_SECONDS):
        self.root, self.interval = root, heartbeat_seconds
        self.path = root / LOCK
        self.reclaimed = ""
        self.owner: Dict[str, Any] = {}
        self._stop = threading.Event()
        self._beat: Optional[threading.Thread] = None

    def _refuse_or_clear(self) -> None:
        try:
            owner = json.loads((self.path / OWNER).read_text(encoding="utf-8"))
            pid, host = int(owner["pid"]), str(owner["host"])
            if pid <= 0:
                raise ValueError("bad pid")
        except (OSError, ValueError, KeyError, TypeError):
            raise RecoveryError(f"{LOCK.as_posix()} has no readable owner; if no dispatch is running, remove it") from None
        if host != socket.gethostname():
            raise RecoveryError(f"dispatch lock is held on another host by {_holder(owner)}; "
                                f"if that dispatch is over, remove {LOCK.as_posix()}")
        if not owner_gone(pid, str(owner.get("start") or ""), str(owner.get("boot") or "")):
            hint = "" if os.name == "posix" else f"; if it is not, remove {LOCK.as_posix()}"
            raise RecoveryError(f"another dispatch is running: {_holder(owner)}{hint}")
        shutil.rmtree(self.path)
        self.reclaimed = f"reclaimed the lock left by {_holder(owner)}"

    def take(self) -> None:
        with _guarded(self.root):
            if os.path.lexists(self.path):
                self._refuse_or_clear()
            pid = os.getpid()
            self.owner = {"pid": pid, "start": start_identity(pid), "boot": boot_id(), "host": socket.gethostname(),
                          "token": uuid.uuid4().hex, "started_at": _now(), "heartbeat": _now()}
            # Built aside and renamed into place, so the lock never exists without its owner.
            staging = self.path.with_name(f"{self.path.name}.{self.owner['token']}")
            staging.mkdir()
            _replace_json(staging / OWNER, self.owner)
            os.rename(staging, self.path)
        self._beat = threading.Thread(target=self._heartbeat, daemon=True)
        self._beat.start()

    def _ours(self) -> bool:
        try:
            return json.loads((self.path / OWNER).read_text(encoding="utf-8"))["token"] == self.owner["token"]
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def _heartbeat(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                if not self._ours():
                    return
                self.owner["heartbeat"] = _now()
                _replace_json(self.path / OWNER, self.owner)
            except OSError:
                pass  # a missed beat is harmless: liveness is judged by the process, not by this time

    def release(self) -> None:
        self._stop.set()
        if self._beat:
            self._beat.join()
        if self._ours():
            shutil.rmtree(self.path, ignore_errors=True)


# ---- what an unfinished dispatch left ------------------------------------------------------------

class RunState:
    """The started, not yet recorded units of the running dispatch. Safe to update from the unit threads."""

    def __init__(self, root: Path, story: str, agent: str, git_settings: Dict[str, str]):
        self.path = root / STATE
        self.data: Dict[str, Any] = {"story": story, "agent": agent, "boot": boot_id(), "git_settings": git_settings,
                                     "units": {}, "integrating": None}
        self._mutex = threading.Lock()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        _replace_json(self.path, self.data)

    def open_unit(self, unit: Dict[str, Any], run_id: str, branch: str, lane: str, base: str, link: str) -> None:
        with self._mutex:
            self.data["units"][unit["id"]] = {"unit": unit, "run_id": run_id, "branch": branch, "lane": lane,
                                              "base": base, "link": link, "started_at": _now(), "groups": []}
            self._save()

    def track_group(self, unit_id: str, pgid: int, running: bool) -> None:
        with self._mutex:
            entry = self.data["units"].get(unit_id)
            if entry is None:
                return
            entry["groups"] = [g for g in entry["groups"] if g["pgid"] != pgid]
            if running:
                entry["groups"].append({"pgid": pgid, "start": start_identity(pgid)})
            self._save()

    def progress(self, unit_id: str, **used: Any) -> None:
        with self._mutex:
            entry = self.data["units"].get(unit_id)
            if entry is None:
                return
            entry.update(used)
            self._save()

    def switch(self, unit_id: str, switch: Dict[str, str]) -> None:
        with self._mutex:
            entry = self.data["units"].get(unit_id)
            if entry is None:
                return
            entry.setdefault("switches", []).append(switch)
            self._save()

    def integration(self, info: Optional[Dict[str, Any]]) -> None:
        with self._mutex:
            self.data["integrating"] = info
            self._save()

    def integration_note(self, key: str, value: Any) -> None:
        with self._mutex:
            if self.data["integrating"] is not None:
                self.data["integrating"][key] = value
                self._save()

    def close_unit(self, unit_id: str) -> None:
        with self._mutex:
            self.data["units"].pop(unit_id, None)
            self._save()

    def finish(self) -> None:
        """Remove the state once nothing is unfinished; otherwise leave it for recovery."""
        with self._mutex:
            if not self.data["units"] and not self.data["integrating"]:
                self.path.unlink(missing_ok=True)


# ---- recovery ------------------------------------------------------------------------------------

class Recovery:
    """Close what a dead dispatch left. Call only while holding the dispatch lock.

    ``git`` runs git in a directory with hooks off; ``settings`` reads the current git config and hooks as plain files.
    """

    def __init__(self, root: Path, git: Any, settings: Any, lanes: Path, state: Optional[Dict[str, Any]] = None):
        self.root, self.git, self.settings, self.lanes = root, git, settings, root / lanes
        self.done: List[str] = []
        self.refused: List[str] = []
        self.records: List[Dict[str, Any]] = []
        self.state = state

    def run(self) -> Dict[str, Any]:
        path = self.root / STATE
        if not path.is_file():
            return {"story": "", "recovered": [], "refused": []}
        self.state = self._read(path)
        story = self.state["story"]
        if not self._stop_processes():
            return self._report(story)
        if not self._git_untouched():
            return self._report(story)
        self._reset_story_tree()
        for unit_id, entry in list(self.state["units"].items()):
            self._close_unit(unit_id, entry)
        (self.root / RUNS / "active.json").unlink(missing_ok=True)
        return self._report(story)

    def settle(self) -> None:
        """Call once the records are written: forget closed units, and the state file when nothing is left."""
        if self.state is None:
            return
        for item in self.records:
            self.state["units"].pop(item["entry"]["unit"]["id"], None)
        if self.refused:
            _replace_json(self.root / STATE, self.state)
        else:
            (self.root / STATE).unlink(missing_ok=True)

    def _report(self, story: str) -> Dict[str, Any]:
        return {"story": story, "recovered": self.done, "refused": self.refused}

    def _read(self, path: Path) -> Dict[str, Any]:
        advice = f"check for leftover agent processes and lanes, then remove {STATE.as_posix()}"
        if self.git(self.root, "ls-files", "--error-unmatch", STATE.as_posix()).returncode == 0:
            raise RecoveryError(f"{STATE.as_posix()} is tracked by git; a repository may not direct recovery")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not re.fullmatch(r"DEV-\d+[a-z]?", data["story"]) or not isinstance(data["git_settings"], dict):
                raise ValueError("bad story or settings")
            for entry in data["units"].values():
                if not RUN_ID.match(entry["run_id"]) or not self._is_lane(entry["lane"]) or not isinstance(entry["groups"], list):
                    raise ValueError("bad unit")
                str(entry["unit"]["id"]), str(entry["base"]), str(entry["link"]), str(entry["branch"])
            info = data["integrating"]
            if info and (not self._is_lane(info["tree"]) or info["unit"] not in data["units"]):
                raise ValueError("bad integration")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise RecoveryError(f"{STATE.as_posix()} cannot be read ({type(exc).__name__}); {advice}") from exc
        return data

    def _is_lane(self, rel: str) -> bool:
        return (self.root / rel).resolve().parent == self.lanes.resolve()

    def _stop_processes(self) -> bool:
        ok = True
        for unit_id, entry in self.state["units"].items():
            for group in list(entry["groups"]):
                stopped = stop_group(group, self.state.get("boot", ""))
                if stopped is False:
                    self.refused.append(f"{unit_id}: process group {group.get('pgid')} could not be confirmed stopped; "
                                        "stop it, then dispatch again")
                    ok = False
                    continue
                entry["groups"].remove(group)
                if stopped:
                    self.done.append(f"{unit_id}: stopped process group {group['pgid']}")
        return ok

    def _git_untouched(self) -> bool:
        """No git command may read config or hooks the dead run could have rewritten."""
        before, after = self.state["git_settings"], self.settings()
        moved = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        for unit_id, entry in self.state["units"].items():
            link = self.root / entry["lane"] / ".git"
            if link.exists() and _sha(link) != entry["link"]:
                moved.append(f"{entry['lane']}/.git")
        if moved:
            self.refused.append(f"git settings changed since the dispatch died: {', '.join(moved[:5])}; inspect them, "
                                f"then restore them or remove {STATE.as_posix()}")
        return not moved

    # -- the story worktree ----------------------------------------------------------------------

    def _lines(self, tree: Path, *args: str) -> List[str]:
        res = self.git(tree, *args)
        if res.returncode != 0:
            raise RecoveryError(f"git {args[0]} failed in {tree.name}: {(res.stderr or res.stdout).strip()[-300:]}")
        return [item for item in res.stdout.split("\0") if item]

    def _blobs(self, tree: Path, rev: str) -> Dict[str, str]:
        if not rev:
            return {}
        out = {}
        for item in self._lines(tree, "ls-tree", "-r", "-z", "--full-tree", rev):
            meta, _, name = item.partition("\t")
            out[name] = meta.split()[2]
        return out

    def _foreign_changes(self, tree: Path, info: Dict[str, Any], entry: Dict[str, Any]) -> "tuple[List[str], List[str], List[str]]":
        """(changes the dead run did not make, changed paths, untracked paths it did make)."""
        status = self._lines(tree, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
        head = self._blobs(tree, "HEAD")
        produced = [self._blobs(tree, info.get("commit", "")), self._blobs(tree, info.get("merged", ""))]
        lane_paths = set(self._lines(tree, "diff", "--name-only", "--no-renames", "-z", entry["base"], info["commit"]))
        docs: Dict[str, str] = info.get("docs") or {}
        index = {}
        for item in self._lines(tree, "ls-files", "-s", "-z"):
            meta, _, name = item.partition("\t")
            _, blob, stage = meta.split()
            index[name] = blob if stage == "0" else "unmerged"
        foreign, changed, untracked = [], [], []
        for item in status:
            code, name = item[:2], item[3:]
            path = tree / name
            current = None
            if path.is_symlink():
                current = "symlink"
            elif path.is_file():
                current = self.git(tree, "hash-object", "--", name).stdout.strip()
            own = {head.get(name)}
            if name in lane_paths:
                own |= {blobs.get(name) for blobs in produced if blobs}
            written = name in docs and path.is_file() and _sha(path) == docs[name]
            mine = (name in lane_paths or name in docs) and (current in own or written) \
                and (index.get(name) in own or (written and index.get(name) == current))
            if code == "??":
                if name in lane_paths or name in docs:  # anything else untracked stays where it is
                    (untracked if mine else foreign).append(name)
                continue
            changed.append(name)
            if not mine:
                foreign.append(name)
        return foreign, changed, untracked

    def _reset_story_tree(self) -> None:
        info = self.state.get("integrating")
        if not info:
            return
        tree, entry = self.root / info["tree"], self.state["units"][info["unit"]]
        if not tree.is_dir():
            self.state["integrating"] = None
            return
        try:
            foreign, changed, untracked = self._foreign_changes(tree, info, entry)
            if foreign:
                self.refused.append(f"{info['tree']} holds changes the dead dispatch did not make: "
                                    f"{', '.join(foreign[:10])}; commit or move them, then dispatch again")
                return
            merging = self.git(tree, "rev-parse", "--verify", "--quiet", "MERGE_HEAD").returncode == 0
            if changed or untracked or merging:
                patch = self.git(tree, "diff", "--binary", "HEAD", "--", ".").stdout
                saved = RUNS / f"{entry['run_id']}.integration.patch"
                (self.root / RUNS).mkdir(parents=True, exist_ok=True)
                (self.root / saved).write_text(redact_secrets(patch), encoding="utf-8")
                res = self.git(tree, "reset", "-q", "--hard", "HEAD")
                if res.returncode != 0:
                    raise RecoveryError(f"git reset failed in {tree.name}: {res.stderr.strip()[-300:]}")
                for name in untracked:
                    (tree / name).unlink(missing_ok=True)
                self.done.append(f"{info['unit']}: saved the half-finished integration to {saved.as_posix()} "
                                 f"and reset {info['tree']}")
            self.state["integrating"] = None
        except (RecoveryError, OSError) as exc:
            self.refused.append(f"{info['tree']}: {exc}")

    # -- the unfinished records ------------------------------------------------------------------

    def _lane_diff(self, entry: Dict[str, Any]) -> "tuple[str, List[str]]":
        lane = self.root / entry["lane"]
        if not (lane / ".git").exists():
            return "", []
        self.git(lane, "clean", "-ffdxq", "--", ".agtoosa")  # local state is never part of a result
        self._lines(lane, "add", "-A", "--", ".")
        files = self._lines(lane, "diff", "--cached", "--name-only", "--no-renames", "-z", entry["base"])
        kept = [f for f in files if not is_sensitive_filename(Path(f))]
        diff = self.git(lane, "diff", "--cached", "--binary", entry["base"], "--", *kept).stdout if kept else ""
        diff += "".join(f"# {f}: looks like a secret, left out; see {entry['lane']}\n" for f in files if f not in kept)
        return diff, files

    def _journalled(self, run_id: str) -> bool:
        try:
            lines = (self.root / ".agtoosa" / "runs.jsonl").read_text(encoding="utf-8").splitlines()
        except OSError:
            return False
        for line in lines:
            try:
                if json.loads(line)["id"] == run_id:
                    return True
            except (ValueError, KeyError, TypeError):
                continue
        return False

    def _close_unit(self, unit_id: str, entry: Dict[str, Any]) -> None:
        info = self.state.get("integrating")
        if info and info["unit"] == unit_id:
            return  # its worktree was refused above; keep it open for the next attempt
        run_id, story = entry["run_id"], self.state["story"]
        if self._journalled(run_id):
            del self.state["units"][unit_id]
            return
        try:
            diff, files = self._lane_diff(entry)
        except (RecoveryError, OSError) as exc:
            self.refused.append(f"{unit_id}: the lane could not be saved: {exc}")
            return
        landed = self.git(self.root, "log", "--format=%(trailers:key=Agtoosa-Unit,valueonly)",
                          f"refs/heads/agtoosa/story/{story}", "--").stdout.split()
        summary = "the dispatch was interrupted " + (
            "after this work was committed to the story branch" if f"{story}:{unit_id}" in landed
            else "before this run finished")
        switches = [s for s in entry.get("switches") or [] if isinstance(s, dict)]
        agent = str((switches[-1].get("to") if switches else "") or self.state.get("agent", ""))
        self.records.append({"entry": entry, "story": story, "agent": agent, "diff": diff, "switches": switches,
                             "acceptance": self.state.get("acceptance") or [],
                             "files": files, "summary": summary, "landed": f"{story}:{unit_id}" in landed})


def _sha(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def write_interrupted(root: Path, item: Dict[str, Any]) -> Dict[str, Any]:
    """Diff, handoff note, run record and evidence line for one unfinished run."""
    entry, story = item["entry"], item["story"]
    unit, run_id = entry["unit"], entry["run_id"]
    runs = root / RUNS
    runs.mkdir(parents=True, exist_ok=True)
    diff = RUNS / f"{run_id}.diff"
    (root / diff).write_text(redact_secrets(item["diff"]), encoding="utf-8")
    tasks = unit.get("tasks", [])
    acceptance = [a for a in item.get("acceptance", []) if isinstance(a, dict) and "id" in a and "text" in a]
    next_action = ("Nothing to redo; check the story branch." if item["landed"]
                   else f"Dispatch {story} again: this unit runs from the start on the story branch.")
    saved = [f"Diff: {diff.as_posix()}"] + [f"Switched {s.get('from')} -> {s.get('to')}: {s.get('reason')}"
                                            for s in item.get("switches", [])]
    note = ho.save_note(root, run_id, ho.run_note(
        story, unit, run_id, f"interrupted: {item['summary']}", acceptance,
        ["Nothing about this run's result was judged after the interruption."], item["files"], "", next_action, saved))
    record = {
        "id": run_id, "agent": item["agent"], "status": "interrupted", "started_at": entry.get("started_at", ""),
        "summary": item["summary"], "stories": [story], "tasks": [f"task:{story}:Task_{t}" for t in tasks], "ticked": [],
        "files": item["files"], "tests": [f for f in item["files"] if f.startswith("tests/")], "unit": unit["id"],
        "branch": entry["branch"], "attempts": entry.get("attempts") or 1, "tokens": entry.get("tokens") or 0, "seconds": 0.0, "diff": diff.as_posix(), "log": "",
        "handoff": note.as_posix(),
    }
    if item.get("switches"):
        record["switches"] = item["switches"]
    with (root / ".agtoosa" / "runs.jsonl").open("a", encoding="utf-8") as fh:
        fh.write("\n" * _torn(root / ".agtoosa" / "runs.jsonl") + json.dumps(record, sort_keys=True) + "\n")
    ledger = root / ".agtoosa" / "evidence" / f"{story}.jsonl"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as fh:
        for task in tasks or [""]:
            fh.write(json.dumps({"kind": "agent_run", "task": task, "run": run_id, "status": "interrupted",
                                 "ticked": False, "at": entry.get("started_at", "")}, sort_keys=True) + "\n")
    return record


def _torn(path: Path) -> int:
    """1 when the last line was cut off mid-write, so the next record must start on a new one."""
    try:
        with path.open("rb") as fh:
            fh.seek(-1, os.SEEK_END)
            return int(fh.read(1) != b"\n")
    except OSError:
        return 0
