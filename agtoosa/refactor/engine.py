"""Autonomous AST Patch Engine (DEV-022 / Stage 22).

Applies safe AST modifications, dead code deletions, and dependency inversion interfaces
to source files with automated unified diff previews, atomic backups, and rollback capabilities.
"""

import ast
from dataclasses import dataclass, field, asdict
import datetime
import difflib
import json
import re
from pathlib import Path
import shutil
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.refactor.dead_code import ZombieSymbol
from agtoosa.refactor.decoupler import DecouplingStrategy


@dataclass
class PatchAction:
    """A single atomic file modification action."""
    action_type: str  # "DELETE_SYMBOL", "INSERT_INTERFACE", "CREATE_FILE"
    file_path: str
    symbol_name: str
    start_line: int = 1
    end_line: int = 1
    code_content: str = ""
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PatchAction":
        return cls(**data)


@dataclass
class PatchPlan:
    """A collection of patch actions forming a coherent refactoring changeset."""
    plan_id: str
    description: str
    actions: List[PatchAction] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "description": self.description,
            "actions": [a.to_dict() for a in self.actions],
            "created_at": self.created_at
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PatchPlan":
        actions = [PatchAction.from_dict(a) for a in data.get("actions", [])]
        return cls(
            plan_id=data["plan_id"],
            description=data.get("description", ""),
            actions=actions,
            created_at=data.get("created_at", "")
        )


class UnsafePathError(ValueError):
    """A patch points outside the workspace or into protected state."""


PROTECTED_DIRS = {".git", ".agtoosa"}
SAFE_ID = re.compile(r"[A-Za-z0-9_\-][A-Za-z0-9_.\-]*")
SOURCE_LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")  # the line ends Python's own parser counts


def _symbol_span(source: str, name: str, start: int, end: int) -> Optional[Tuple[int, int]]:
    """The lines the named Python symbol fills, decorators included, or None when it is not on these lines."""
    try:
        tree = ast.parse(source.encode("utf-8"))
    except (SyntaxError, ValueError):
        return None
    for item in ast.walk(tree):
        if (isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and (item.name, item.lineno, item.end_lineno) == (name, start, end)):
            return min([start] + [d.lineno for d in item.decorator_list]), end
    return None


class RefactorEngine:
    """Executes safe code mutations, diff generation, and transactional backups."""

    def __init__(self, workspace_root: Optional[Path] = None):
        self.workspace_root = (workspace_root or Path.cwd()).resolve()
        self.backups_dir = self.workspace_root / ".agtoosa" / "refactor_backups"

    def _safe_path(self, rel_path: str) -> Path:
        """Return the workspace file for rel_path, refusing escapes (including via symlinks) and protected folders."""
        candidate = Path(rel_path)
        resolved = (self.workspace_root / candidate).resolve()
        if candidate.is_absolute() or not resolved.is_relative_to(self.workspace_root):
            raise UnsafePathError(f"'{rel_path}' is outside the workspace")
        if PROTECTED_DIRS.intersection(part.lower() for part in resolved.relative_to(self.workspace_root).parts):
            raise UnsafePathError(f"'{rel_path}' is in a protected folder")
        return self.workspace_root / candidate

    def create_dead_code_plan(
        self,
        zombies: List[ZombieSymbol],
        min_confidence: str = "high"
    ) -> PatchPlan:
        """Formulate a safe dead-code pruning plan from identified zombie symbols."""
        confidence_ranks = {"low": 1, "medium": 2, "high": 3}
        target_rank = confidence_ranks.get(min_confidence.lower(), 3)

        plan_id = f"prune_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        actions: List[PatchAction] = []

        for z in zombies:
            z_rank = confidence_ranks.get(z.confidence.lower(), 1)
            if z.safe_to_delete and z_rank >= target_rank:
                actions.append(
                    PatchAction(
                        action_type="DELETE_SYMBOL",
                        file_path=z.path,
                        symbol_name=z.name,
                        start_line=z.start_line,
                        end_line=z.end_line,
                        reason=f"Dead code removal: {z.reason} ({z.confidence} confidence)"
                    )
                )

        return PatchPlan(
            plan_id=plan_id,
            description=f"Prune {len(actions)} unreachable zombie symbols (confidence >= {min_confidence})",
            actions=actions
        )

    def create_decouple_plan(
        self,
        strategy: DecouplingStrategy,
        target_path: Optional[str] = None
    ) -> PatchPlan:
        """Formulate an interface insertion patch plan from a decoupling strategy."""
        plan_id = f"decouple_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        actions: List[PatchAction] = []

        # If no specific target path is given, generate an interface file
        if not target_path:
            clean_name = strategy.proposed_interface_name.lower().replace("interface", "").replace("protocol", "")
            target_path = f"agtoosa/core/interfaces/{clean_name}.py"

        actions.append(
            PatchAction(
                action_type="INSERT_INTERFACE",
                file_path=target_path,
                symbol_name=strategy.proposed_interface_name,
                code_content=strategy.generated_code_stub,
                reason=f"Cycle Decoupling: {strategy.rationale}"
            )
        )

        return PatchPlan(
            plan_id=plan_id,
            description=f"Decouple cyclic dependency: {strategy.proposed_interface_name}",
            actions=actions
        )

    def _source_text(self, rel_path: str) -> str:
        """The file's text with its own line endings, or '' when there is no such file."""
        full_path = self._safe_path(rel_path)
        return full_path.read_bytes().decode("utf-8") if full_path.exists() else ""

    def stale_target(self, plan: PatchPlan) -> Optional[str]:
        """Why a deletion in this plan cannot be trusted, or None when every target is where the plan says."""
        for act in plan.actions:
            if act.action_type != "DELETE_SYMBOL":
                continue
            where = f"'{act.symbol_name}' in {act.file_path} (lines {act.start_line}-{act.end_line})"
            if not act.file_path.endswith(".py"):
                self._safe_path(act.file_path)
                return f"{where} was not deleted: only Python code can be deleted safely."
            try:
                found = _symbol_span(self._source_text(act.file_path), act.symbol_name, act.start_line, act.end_line)
            except (OSError, UnicodeDecodeError):
                found = None
            if not found:
                return f"{where} is not there any more. Nothing was changed. Run 'agtoosa graph build' and try again."
        return None

    def patched_files(self, plan: PatchPlan, sources: Optional[Dict[str, str]] = None) -> Dict[str, Tuple[str, str]]:
        """Each file's text before and after the plan. ``sources`` replaces what is on disk."""
        actions_by_file: Dict[str, List[PatchAction]] = {}
        for a in plan.actions:
            actions_by_file.setdefault(a.file_path, []).append(a)

        result: Dict[str, Tuple[str, str]] = {}
        for rel_path, actions in actions_by_file.items():
            original = sources[rel_path] if sources is not None else self._source_text(rel_path)
            lines = SOURCE_LINE.findall(original)
            spans = [_symbol_span(original, a.symbol_name, a.start_line, a.end_line)
                     for a in actions if a.action_type == "DELETE_SYMBOL"]
            # A set of lines, so a method inside a deleted class is removed once.
            gone = {n for span in spans if span for n in range(span[0], span[1] + 1)}
            kept = [line for n, line in enumerate(lines, start=1) if n not in gone]
            kept += [a.code_content.strip() + "\n\n" for a in actions if a.action_type == "INSERT_INTERFACE"]
            result[rel_path] = (original, "".join(kept))
        return result

    def generate_diffs(self, plan: PatchPlan) -> Dict[str, str]:
        """Compute unified diffs for all affected files without modifying disk."""
        return self.diff_texts(self.patched_files(plan))

    @staticmethod
    def diff_texts(texts: Dict[str, Tuple[str, str]]) -> Dict[str, str]:
        """A unified diff for each file whose (before, after) texts differ."""
        diffs: Dict[str, str] = {}
        for rel_path, (before, after) in texts.items():
            diff_text = "".join(difflib.unified_diff(
                before.splitlines(keepends=True),
                after.splitlines(keepends=True),
                fromfile=f"a/{rel_path}",
                tofile=f"b/{rel_path}"
            ))
            if diff_text:
                diffs[rel_path] = diff_text
        return diffs

    def _now(self) -> datetime.datetime:
        """The current UTC time; tests replace it with a fixed clock."""
        return datetime.datetime.now(datetime.timezone.utc)

    def new_backup_dir(self, plan_id: str) -> Path:
        """Create a fresh backup folder that no earlier apply owns (DEV-313)."""
        base = f"{plan_id}_{self._now().strftime('%Y%m%dT%H%M%S%f')}"
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        candidate, number = base, 2
        while True:
            try:
                (self.backups_dir / candidate).mkdir(exist_ok=False)
                return self.backups_dir / candidate
            except FileExistsError:
                candidate, number = f"{base}_{number}", number + 1

    def create_backup(self, plan: PatchPlan, rel_paths: List[str],
                      backup_dir: Optional[Path] = None) -> Path:
        """Copy the files a plan will touch, with a manifest that rollback() reads."""
        backup_snapshot_dir = backup_dir or self.backups_dir / plan.plan_id
        backup_snapshot_dir.mkdir(parents=True, exist_ok=True)

        manifest: Dict[str, Any] = {
            "plan_id": plan.plan_id,
            "backup_id": backup_snapshot_dir.name,
            "description": plan.description,
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "files": []
        }
        for rel_path in rel_paths:
            src_file = self.workspace_root / rel_path
            dst_file = backup_snapshot_dir / rel_path
            if src_file.exists():
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_file, dst_file)
            manifest["files"].append({"path": rel_path, "existed": src_file.exists()})

        (backup_snapshot_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
        return backup_snapshot_dir

    def apply_plan(self, plan: PatchPlan, dry_run: bool = False, verify: bool = True) -> Dict[str, Any]:
        """Apply patch actions with atomic backup creation and rollback manifest."""
        if not SAFE_ID.fullmatch(plan.plan_id):
            raise UnsafePathError(f"invalid plan id '{plan.plan_id}'")
        stale = self.stale_target(plan)
        if stale:
            return {
                "plan_id": plan.plan_id,
                "status": "stale_target",
                "error": stale,
                "files_affected": 0,
                "diffs": {}
            }
        diffs = self.generate_diffs(plan)

        if dry_run:
            return {
                "plan_id": plan.plan_id,
                "status": "dry_run",
                "files_affected": len(diffs),
                "diffs": diffs
            }

        if not diffs:
            return {
                "plan_id": plan.plan_id,
                "status": "noop",
                "files_affected": 0,
                "diffs": {}
            }

        # Read what will be written first, then create the atomic backup snapshot
        patched = self.patched_files(plan)
        backup_snapshot_dir = self.create_backup(plan, list(diffs), self.new_backup_dir(plan.plan_id))
        backup_id = backup_snapshot_dir.name

        # Apply modifications
        for rel_path in diffs:
            full_path = self.workspace_root / rel_path
            modified_text = patched[rel_path][1]
            if rel_path.endswith(".py"):
                try:
                    ast.parse(modified_text.encode("utf-8"))
                except SyntaxError as exc:
                    # Syntax validation guard: reject invalid patch and immediately restore repository
                    self.rollback(backup_id)
                    return {
                        "plan_id": plan.plan_id,
                        "status": "rolled_back_on_failure",
                        "backup_id": backup_id,
                        "error": f"Syntax/compilation error in {rel_path}: {exc}",
                        "files_affected": 0,
                        "diffs": diffs
                    }

            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_bytes(modified_text.encode("utf-8"))

        # Post-apply automated verification gate
        if verify:
            verification_ok, error_msg = self.verify_workspace(list(diffs.keys()))
            if not verification_ok:
                # Immediate automatic rollback to guarantee repo integrity
                self.rollback(backup_id)
                return {
                    "plan_id": plan.plan_id,
                    "status": "rolled_back_on_failure",
                    "backup_id": backup_id,
                    "error": error_msg,
                    "files_affected": 0,
                    "diffs": diffs
                }

        return {
            "plan_id": plan.plan_id,
            "status": "applied",
            "backup_id": backup_id,
            "backup_dir": str(backup_snapshot_dir),
            "files_affected": len(diffs),
            "diffs": diffs
        }

    def verify_workspace(self, modified_files: Optional[List[str]] = None) -> Tuple[bool, Optional[str]]:
        """Verify that modified files compile cleanly and core CLI/engine smoke tests pass."""
        import py_compile
        import subprocess
        import sys

        # 1. Syntax & compilation check on modified Python files
        if modified_files:
            for rel in modified_files:
                full = self.workspace_root / rel
                if full.suffix == ".py" and full.exists():
                    try:
                        py_compile.compile(str(full), doraise=True)
                    except Exception as e:
                        return False, f"Syntax/compilation error in {rel}: {e}"

        # 2. Smoke check: if .agtoosa/graph.db exists in this workspace, invoke status command to ensure graph engine and CLI load without errors
        db_path = self.workspace_root / ".agtoosa" / "graph.db"
        if db_path.exists():
            python_bin = sys.executable
            # Make the running agtoosa package importable in the child even when
            # it is not pip-installed (e.g. a source checkout or CI sandbox).
            import os
            pkg_root = str(Path(__file__).resolve().parents[2])
            env = dict(os.environ)
            env["PYTHONPATH"] = os.pathsep.join(
                [p for p in (pkg_root, env.get("PYTHONPATH")) if p]
            )
            try:
                res = subprocess.run(
                    [python_bin, "-m", "agtoosa.cli.main", "graph", "status"],
                    cwd=str(self.workspace_root),
                    env=env,
                    capture_output=True,
                    text=True, encoding="utf-8", errors="replace",
                    timeout=15
                )
                if res.returncode != 0:
                    err = (res.stderr or res.stdout or "").strip()
                    err_lines = [l for l in err.splitlines() if l.strip()]
                    summary = err_lines[-1] if err_lines else f"Exited with code {res.returncode}"
                    return False, f"Smoke verification failed ('agtoosa graph status'): {summary}"
            except Exception as e:
                return False, f"Smoke verification error: {e}"

        return True, None

    def rollback(self, backup_id: str) -> bool:
        """Roll back an applied refactoring plan by restoring original files from backup."""
        if not SAFE_ID.fullmatch(backup_id):
            return False
        snapshot_dir = self.backups_dir / backup_id
        manifest_file = snapshot_dir / "manifest.json"

        if not manifest_file.exists():
            return False

        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))

        # Check every entry before restoring any, so a tampered manifest changes nothing.
        try:
            for item in manifest.get("files", []):
                self._safe_path(item["path"])
        except UnsafePathError:
            return False

        for item in manifest.get("files", []):
            rel_path = item["path"]
            full_path = self.workspace_root / rel_path
            backup_file = snapshot_dir / rel_path

            if item.get("existed"):
                if backup_file.exists():
                    full_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(backup_file, full_path)
            else:
                # File was created by patch; delete it on rollback
                if full_path.exists():
                    full_path.unlink()

        return True

    def list_backups(self) -> List[Dict[str, Any]]:
        """List rollback snapshots newest first; ``backup_id`` is the folder to roll back (DEV-313)."""
        if not self.backups_dir.exists():
            return []

        backups: List[Dict[str, Any]] = []
        for d in sorted(self.backups_dir.iterdir()):
            manifest_file = d / "manifest.json"
            if d.is_dir() and manifest_file.exists():
                try:
                    data = json.loads(manifest_file.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if isinstance(data, dict):
                    backups.append({**data, "backup_id": d.name})
        timed = [b for b in backups if isinstance(b.get("created_at"), str) and b["created_at"]]
        untimed = [b for b in backups if b not in timed]
        timed.sort(key=lambda b: b["backup_id"])
        timed.sort(key=lambda b: b["created_at"], reverse=True)
        return timed + untimed
