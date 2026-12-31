"""Recoverable multi-file publication for story and version shipping."""

import os
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path

from agtoosa.core import safe_write


@contextmanager
def shipping(root: Path, error: type[ValueError]):
    """Run recovery before readiness and preserve the caller's CLI error contract."""
    try:
        with ReleaseTransaction(root) as tx:
            yield tx
            tx.commit()
    except (OSError, sqlite3.Error, ValueError) as exc:
        if isinstance(exc, error):
            raise
        raise error(f"release failed: {exc}") from exc


def _bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _publish(path: Path, expected: bytes | None, data: bytes | None) -> None:
    """Install complete bytes, checking again after preparing the replacement."""
    tmp = None
    try:
        if data is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            if expected is not None:
                tmp.chmod(path.stat().st_mode & 0o777)
        if _bytes(path) != expected:
            raise ValueError(f"concurrent release edit: {path.name}")
        if data is None:
            path.unlink()
        elif expected is None:
            os.link(tmp, path)  # never replace a newly created destination
        else:
            os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


class ReleaseTransaction:
    """Snapshot reads, stage outputs in memory and journal before publication.

    A committed journal survives process interruption. Hold the SQLite writer
    lock while publishing or recovering; another shipper may recover first.
    """

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.before: dict[Path, bytes | None] = {}
        self.after: dict[Path, bytes | None] = {}
        journal = self._checked(self.root / ".agtoosa/release.sqlite")
        journal.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(journal, timeout=0)
        try:
            self.db.execute("CREATE TABLE IF NOT EXISTS pending (name TEXT PRIMARY KEY, old BLOB, new BLOB)")
            self.recover()
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    def _checked(self, path: Path) -> Path:
        path = path.absolute()
        rel = path.relative_to(self.root)
        if ".." in rel.parts or path.resolve() != path:
            raise ValueError(f"unsafe release path: {path.name}")
        return path

    def read(self, path: Path, default: str = "") -> str:
        path = self._checked(path)
        if path not in self.before:
            self.before[path] = _bytes(path)
        data = self.before[path]
        return default if data is None else data.decode("utf-8").replace("\r\n", "\n")

    def write(self, path: Path, text: str) -> None:
        self.read(path)
        if safe_write.has_secret(text):
            raise safe_write.SafeWriteError(f"refusing possible credential in {path.name}")
        self.after[path.absolute()] = safe_write.same_newlines(path, text).encode("utf-8")

    def archive(self, source: Path, target: Path, text: str) -> None:
        self.read(source)
        self.read(target)
        if self.before[target.absolute()] is not None:
            raise ValueError(f"archive already exists: {target.name}")
        self.write(target, safe_write.same_newlines(source, text))
        self.after[source.absolute()] = None

    def recover(self) -> None:
        """Restore only our own outputs. Preserve conflicting edits for resolution."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            conflicts = []
            for name, old, new in self.db.execute("SELECT * FROM pending ORDER BY rowid DESC"):
                path = self._checked(self.root / name)
                current = _bytes(path)
                if current == old:
                    continue
                if current != new:
                    conflicts.append(name)
                else:
                    _publish(path, new, old)
            if conflicts:
                raise ValueError("release recovery blocked by edits: " + ", ".join(conflicts))
            self.db.execute("DELETE FROM pending")

    def commit(self) -> None:
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM pending").fetchone():
                raise ValueError("another release is pending; retry")
            for path, old in self.before.items():
                if _bytes(self._checked(path)) != old:
                    raise ValueError(f"concurrent release edit: {path.name}")
            for path, new in self.after.items():
                self.db.execute("INSERT INTO pending VALUES (?, ?, ?)",
                                (str(path.relative_to(self.root)), self.before[path], new))
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                journal = self.db.execute("SELECT * FROM pending ORDER BY rowid").fetchall()
                expected = [(str(p.relative_to(self.root)), self.before[p], new) for p, new in self.after.items()]
                if journal != expected:
                    raise ValueError("release interrupted; retry")
                for path, new in self.after.items():
                    _publish(self._checked(path), self.before[path], new)
                self.db.execute("DELETE FROM pending")
        except BaseException:
            self.recover()
            raise
