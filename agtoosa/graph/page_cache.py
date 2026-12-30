"""Builds the Studio page in the background and keeps it until its sources change.

A large graph takes many seconds to turn into a page. Building it inside the request left the
browser on a blank tab, and every reload paid the full price again.
"""

import os
import threading
from collections.abc import Callable
from pathlib import Path

from agtoosa.graph.store import GraphStore

PAGE_WAIT_SECONDS = 2.0  # a small graph is answered directly; a larger one gets PREPARING_PAGE meanwhile

# Reloading keeps the address fragment, which carries the session token.
PREPARING_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Preparing Agtoosa Studio</title>
<noscript><meta http-equiv="refresh" content="2"></noscript>
</head>
<body style="font-family:system-ui,-apple-system,sans-serif;background:#0b0f19;color:#f8fafc;display:grid;place-items:center;height:100vh;margin:0;">
  <main role="status" style="text-align:center;">
    <h1 style="font-size:1.3rem;">Preparing Studio…</h1>
    <p style="color:#94a3b8;">Reading the code graph. A large project can take several seconds; this page opens by itself.</p>
  </main>
  <script>setTimeout(() => window.location.reload(), 500);</script>
</body>
</html>"""


def _file_mark(path: Path) -> tuple[int, int]:
    try:
        info = os.stat(path)
    except OSError:
        return (0, 0)
    return (info.st_mtime_ns, info.st_size) if info.st_size else (0, 0)


class StudioPageCache:
    """One page, built by one thread at a time and shared by every request."""

    def __init__(self, store: GraphStore, workspace_root: Path, web_dir: Path, render: Callable[[], str]):
        self._store = store
        self._root = Path(workspace_root)
        self._web_dir = web_dir
        self._render = render
        self._lock = threading.Lock()
        self._built = threading.Event()
        self._building = False
        self._awaited = False  # someone is on the preparing page, so the next finished build is theirs
        self._payload: bytes | None = None
        self._payload_mark: tuple | None = None
        self._failure: Exception | None = None

    def source_mark(self) -> tuple:
        """Changes when the graph, an indexed file or a Studio asset changes."""
        db = Path(self._store.db_path)
        files = [db, db.with_name(db.name + "-wal")]
        files += [self._root / rel for rel in sorted(self._store.get_fingerprints())]
        files += sorted(p for p in self._web_dir.rglob("*") if p.is_file())
        return tuple(_file_mark(path) for path in files)

    def warm_page(self) -> None:
        """Start building now unless a build is already running."""
        with self._lock:
            if self._building:
                return
            self._building = True
            self._built.clear()
        threading.Thread(target=self._build_page, name="studio-page", daemon=True).start()

    def _build_page(self) -> None:
        payload, mark, failure = None, None, None
        try:
            mark = self.source_mark()  # taken first: a change during the build makes the page stale
            payload = self._render().encode("utf-8")
        except Exception as exc:  # noqa: BLE001 - reported to the waiting request
            failure = exc
        with self._lock:
            self._payload, self._payload_mark, self._failure = payload, mark, failure
            self._building = False
            self._built.set()

    def current_page(self, wait: float = PAGE_WAIT_SECONDS) -> bytes | None:
        """The page, or None while it is still being built. Raises what the build raised."""
        with self._lock:
            # Files that change all the time must not keep a waiting browser waiting forever.
            ready = self._awaited and not self._building
        if not ready and (self._building or self._payload is None or self.source_mark() != self._payload_mark):
            self.warm_page()
            if not self._built.wait(wait):
                with self._lock:
                    self._awaited = True
                return None
        with self._lock:
            self._awaited = False
            if self._failure is not None:
                failure, self._failure = self._failure, None
                raise failure
            return self._payload
