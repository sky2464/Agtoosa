"""Prune dead code: rescan, delete, run the project's tests, and put back only what they need (DEV-312).

The command line and Studio both prune through ``run_prune``. Every state it writes is built from the files
as they were before the prune, and a file someone else edits meanwhile is never overwritten.
"""

import ast
import json
from pathlib import Path
import shutil
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from agtoosa.core.local_process import command_argv
from agtoosa.graph.store import GraphStore
from agtoosa.refactor.dead_code import DeadCodePruner, DeadCodeReport
from agtoosa.refactor.engine import PatchAction, PatchPlan, RefactorEngine

LOCK_NAME = "prune.lock"
TEST_SECONDS = 15 * 60
EXTRA_RUNS = 10
NO_TESTS = ("tests were not run. Pass --test \"<command>\", or save \"test_command\" in .agtoosa/dispatch.json.")

__benchmark_args__ = {"parse_symbol": ("src/shop.py:old_price:12",)}


def parse_symbol(text: str) -> Tuple[str, str, int]:
    """(path, name, line) from ``PATH:NAME`` or ``PATH:NAME:LINE``; the line is 0 when it is not given."""
    path, _, name = text.rpartition(":")
    line = "0"
    if name.isdecimal():
        line = name
        path, _, name = path.rpartition(":")
    if not path or not name:
        raise ValueError(f"'{text}' is not PATH:NAME or PATH:NAME:LINE")
    return Path(path).as_posix(), name, int(line)


class PruneStopped(Exception):
    """The prune cannot go on. The files are put back before this reaches the caller."""


def saved_test_command(root: Path) -> str:
    """The test command a person saved for this workspace. One that came with the repository is refused."""
    from agtoosa.workflow import dispatch as dp
    if not (root / dp.CONFIG).is_file():
        return ""
    try:
        return str(dp.load_config(root).get("test_command") or "")
    except dp.DispatchError as exc:
        raise PruneStopped(str(exc)) from exc


class _Trial:
    """Writes the files with some symbols deleted, and runs the tests on them."""

    def __init__(self, engine: RefactorEngine, plan: PatchPlan, argv: List[str], say: Callable[[str], None]):
        self.engine, self.plan, self.argv, self.say = engine, plan, argv, say
        self.backup_id = ""
        self.extra_runs = -1  # the first run after the deletion is not an extra one
        self.last_output = ""
        # Decoded without newline translation, so line endings survive.
        self.originals = {a.file_path: (engine.workspace_root / a.file_path).read_bytes().decode("utf-8") for a in plan.actions}
        self.on_disk = dict(self.originals)

    def _texts(self, actions: List[PatchAction]) -> Dict[str, str]:
        changed = self.engine.patched_files(PatchPlan(self.plan.plan_id, "", actions), self.originals)
        return {**self.originals, **{path: after for path, (_, after) in changed.items()}}

    def parses(self, actions: List[PatchAction]) -> bool:
        try:
            for text in self._texts(actions).values():
                ast.parse(text.encode("utf-8"))
        except (SyntaxError, ValueError):
            return False
        return True

    def edited(self) -> List[str]:
        """Files that no longer hold what the prune wrote."""
        found = []
        for path, text in self.on_disk.items():
            full = self.engine.workspace_root / path
            if not full.is_file() or full.read_bytes() != text.encode("utf-8"):
                found.append(path)
        return found

    def put(self, actions: List[PatchAction], leave: Tuple[str, ...] = ()) -> None:
        texts = self._texts(actions)
        for path, text in texts.items():
            if text != self.on_disk[path] and path not in leave:
                if path in self.edited():
                    raise PruneStopped(f"{path} was edited while the tests ran")
                (self.engine.workspace_root / path).write_bytes(text.encode("utf-8"))
                self.on_disk[path] = text

    def put_back(self) -> List[str]:
        """Restore every file, except the ones someone else edited; those are returned."""
        theirs = [path for path in self.edited() if self.on_disk[path] != self.originals[path]]
        self.put([], leave=tuple(theirs))
        return theirs

    def tests_pass(self) -> bool:
        from agtoosa.workflow import agent_adapters as aa
        from agtoosa.workflow import dispatch as dp
        # No bytecode: two states of a file written in one second can look the same to Python's cache.
        env = {**dp._check_env(), "PYTHONDONTWRITEBYTECODE": "1"}
        code, output, timed_out = aa.bounded_run(self.argv, self.engine.workspace_root, env, TEST_SECONDS)
        late = f"\nstopped after {TEST_SECONDS // 60} minutes" if timed_out else ""
        self.last_output = dp._tail(output) + late
        return code == 0 and not timed_out

    def works(self, actions: List[PatchAction]) -> bool:
        """Whether the project still parses and passes its tests with these symbols deleted."""
        if not self.parses(actions):
            return False
        self.put(actions)
        if not self.argv:
            return True
        if self.extra_runs >= EXTRA_RUNS:
            raise PruneStopped(f"the symbols your tests need were not found in {EXTRA_RUNS} extra test runs")
        self.extra_runs += 1
        self.say(f"   🧪 Running your tests with {len(actions)} symbol(s) deleted...")
        return self.tests_pass()

    def split_wrong(self) -> Tuple[List[PatchAction], List[PatchAction]]:
        """(deleted, needed): halve a failing group until each symbol the project needs stands alone."""
        good: List[PatchAction] = []
        needed: List[PatchAction] = []

        def look(group: List[PatchAction], fails: bool) -> None:
            if not fails and self.works(good + group):
                good.extend(group)
            elif len(group) == 1:
                needed.extend(group)
            else:
                middle, before = len(group) // 2, len(needed)
                look(group[:middle], False)
                # The whole group fails, so when its first half is fine the second half is not.
                look(group[middle:], len(needed) == before)

        look(list(self.plan.actions), False)
        self.put(good)
        return good, needed


def _rescan(root: Path, store: GraphStore) -> None:
    from agtoosa.parser import ParserEngine
    from agtoosa.review.freshness import stale_reason
    if not stale_reason(store, root):
        return
    try:
        ParserEngine().index_workspace(root, store, clean=False)
        left = stale_reason(store, root)
    except Exception as exc:  # any parser or database error means the list cannot be trusted
        raise PruneStopped(f"the rescan failed: {exc}") from exc
    if left:
        raise PruneStopped(f"the rescan did not finish. {left}")


def _candidates(root: Path, store: GraphStore, engine: RefactorEngine, min_confidence: str,
                only: Optional[Tuple[str, str, int]]) -> Tuple[DeadCodeReport, PatchPlan, str]:
    """Rescan and plan. The text says why ``only`` cannot be deleted."""
    _rescan(root, store)
    report = DeadCodePruner(store, root).analyze(min_confidence="low" if only else min_confidence)
    why = ""
    chosen = report.zombies
    if only:
        path, name, line = only
        chosen = [z for z in report.zombies if (z.path, z.name) == (path, name)]
        if len(chosen) > 1:
            found = ", ".join(str(z.start_line) for z in chosen)
            chosen = [z for z in chosen if z.start_line == line]
            why = "" if chosen else f"'{name}' in {path} is defined more than once (lines {found}). Add the line"
        if not chosen:
            why = why or f"'{name}' in {path} is in use or no longer there"
        elif not chosen[0].safe_to_delete:
            why = f"'{name}' in {path} needs review: {chosen[0].review_reason}"
    plan = engine.create_dead_code_plan(chosen, min_confidence=min_confidence)
    if only and not why and not plan.actions:
        why = f"'{name}' in {path} is only a {chosen[0].confidence}-confidence candidate"
    unread = set(json.loads(store.get_metadata("parse_failures") or "[]")) & {a.file_path for a in plan.actions}
    if unread:
        raise PruneStopped(f"{', '.join(sorted(unread))} could not be parsed")
    return report, plan, why


def _named(actions: List[PatchAction]) -> List[Dict[str, str]]:
    return [{"name": a.symbol_name, "path": a.file_path} for a in actions]


def run_prune(root: Path, store: GraphStore, min_confidence: str = "high", dry_run: bool = False,
              test_command: Optional[str] = None, only: Optional[Tuple[str, str, int]] = None,
              say: Callable[[str], None] = lambda text: None,
              on_report: Callable[[DeadCodeReport], None] = lambda report: None) -> Dict[str, Any]:
    """Delete the dead code found in the files as they are now, or only the (path, name, line) given.

    The status is ``applied``, ``dry_run``, ``noop`` (nothing to delete) or ``stopped`` (see ``error``).
    """
    from agtoosa.workflow import auto_refresh
    root = Path(root).resolve()
    result: Dict[str, Any] = {"status": "stopped", "files_affected": 0, "diffs": {}, "deleted": [], "kept": [],
                              "tests": "not run", "error": ""}
    lock = root / ".agtoosa" / LOCK_NAME
    token, _ = auto_refresh._acquire_lock(lock, time.monotonic())
    if token is None:
        return {**result, "error": "another prune is running in this workspace. Nothing was changed."}
    trial: Optional[_Trial] = None
    try:
        engine = RefactorEngine(root)
        report, plan, why = _candidates(root, store, engine, min_confidence, only)
        on_report(report)
        if dry_run and plan.actions:
            preview = engine.apply_plan(plan, dry_run=True)
            return {**result, **preview, "status": preview["status"] if preview["status"] == "dry_run" else "stopped",
                    "deleted": _named(plan.actions)}
        if not plan.actions:
            return {**result, "status": "noop", "error": why}

        argv = command_argv(saved_test_command(root) if test_command is None else test_command)
        if argv:
            say("\n   🧪 Running your tests before deleting anything...")
            before = _Trial(engine, plan, argv, say)
            if not before.tests_pass():
                raise PruneStopped(f"your tests already fail, so nothing can be checked:\n{before.last_output}")
            _, plan, why = _candidates(root, store, engine, min_confidence, only)  # the tests took time
            if not plan.actions:
                return {**result, "status": "noop", "error": why, "tests": "passed"}
        stale = engine.stale_target(plan)
        if stale:
            raise PruneStopped(stale)

        base_id, number = plan.plan_id, 2
        while (engine.backups_dir / plan.plan_id).exists():
            plan.plan_id, number = f"{base_id}_{number}", number + 1
        trial = _Trial(engine, plan, argv, say)
        backup_dir = engine.create_backup(plan, list(trial.originals))
        trial.backup_id = plan.plan_id

        good, needed = trial.split_wrong()
        changed = [path for path, text in trial.on_disk.items() if text != trial.originals[path]]
        healthy, problem = engine.verify_workspace(changed)
        if not healthy:
            raise PruneStopped(str(problem))
        kept = [{**entry, "reason": "your tests need it" if trial.parses(good + [action])
                 else "deleting it would break the file's syntax"} for entry, action in zip(_named(needed), needed)]
        done = {**result, "tests": "passed" if argv else "not run", "kept": kept, "deleted": _named(good)}
        if not good:
            shutil.rmtree(backup_dir)
            why = "; ".join(f"'{k['name']}' in {k['path']} was kept: {k['reason']}" for k in kept)
            return {**done, "status": "noop", "error": why}
        return {**done, "status": "applied", "plan_id": plan.plan_id, "backup_id": plan.plan_id,
                "files_affected": len(changed),
                "diffs": engine.diff_texts({path: (trial.originals[path], trial.on_disk[path]) for path in changed})}
    except (Exception, KeyboardInterrupt) as exc:
        reason = "it was interrupted" if isinstance(exc, KeyboardInterrupt) else str(exc)
        theirs = trial.put_back() if trial else []
        if theirs:
            reason += (f". Your edit in {', '.join(theirs)} was kept, so symbols deleted there are still gone. "
                       f"The files as they were before the prune are in backup {trial.backup_id}")
            return {**result, "error": reason, "backup_id": trial.backup_id}
        if trial and trial.backup_id:
            shutil.rmtree(engine.backups_dir / trial.backup_id, ignore_errors=True)  # it holds nothing that changed
        return {**result, "error": f"{reason.rstrip('.')}. Nothing was changed."}
    finally:
        auto_refresh._release_lock(lock, token)
