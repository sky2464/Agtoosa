"""Local operator policy and transactional run state. Never read checkout settings."""

import json
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

MODES = ("observe", "assist", "build", "supervised", "autonomous", "full-auto")
SCOPES = ("global", "repository", "story", "run")
GRANTS = ("integrate", "publish")
_TRANSITIONS = {"pause": "paused", "resume": "running", "stop": "stopped"}


def _key(root, run, story=None):
    if not isinstance(run, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", run):
        raise ValueError("Invalid run ID")
    if story is not None and not re.fullmatch(r"DEV-[0-9]+", story):
        raise ValueError("Expected a DEV-n story")
    return str(Path(root).resolve()), run


@contextmanager
def _store(repo):
    directory = Path.home().resolve() / ".agtoosa-autonomy"
    path = directory / "controls.sqlite3"
    if directory.is_symlink() or path.is_symlink() or directory.is_relative_to(repo):
        raise ValueError("Operator storage must be outside the workspace")
    directory.mkdir(mode=0o700, exist_ok=True)
    try:
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS policies (scope TEXT PRIMARY KEY, mode TEXT, grants TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS runs (repo TEXT, run TEXT, status TEXT DEFAULT 'running', "
                       "checkpoint TEXT, PRIMARY KEY(repo,run))")
            db.execute("CREATE TABLE IF NOT EXISTS events (repo TEXT, run TEXT, event TEXT, "
                       "created TEXT DEFAULT CURRENT_TIMESTAMP)")
            yield db
    except sqlite3.Error as exc:
        raise OSError("Cannot access autonomy controls") from exc


def _scopes(repo, story, run):
    return {"global": ["global"], "repository": ["repository", repo],
            "story": ["story", repo, story], "run": ["run", repo, run]}


def _validate(mode, grants):
    if mode not in MODES or not isinstance(grants, list) or any(g not in GRANTS for g in grants):
        raise ValueError("Invalid automation policy")
    if grants and mode != "full-auto":
        raise ValueError("Integration and publication require full-auto")


def set_policy(root, mode, *, scope="repository", story=None, run="default", permissions=()):
    """Explicit operator action. Replace, never inherit or union, the selected grants."""
    repo, run = _key(root, run, story)
    if scope not in SCOPES or (scope == "story") != (story is not None):
        raise ValueError("Specify --story only with --scope story")
    grants = list(permissions)
    _validate(mode, grants)
    key = json.dumps(_scopes(repo, story, run)[scope])
    with _store(repo) as db:
        db.execute("INSERT OR REPLACE INTO policies VALUES (?, ?, ?)", (key, mode, json.dumps(grants)))


def _state(db, key):
    row = db.execute("SELECT status, checkpoint FROM runs WHERE repo=? AND run=?", key).fetchone()
    if row is None:
        return "running", None
    if row[0] not in _TRANSITIONS.values():
        raise ValueError("Invalid stored run status")
    return row


def get_policy(root, *, story=None, run="default"):
    repo, run = _key(root, run, story)
    result = {"scope": "default", "mode": "observe", "permissions": []}
    with _store(repo) as db:
        result["status"] = _state(db, (repo, run))[0]
        for scope, parts in _scopes(repo, story, run).items():
            if None in parts:
                continue
            row = db.execute("SELECT mode, grants FROM policies WHERE scope=?", (json.dumps(parts),)).fetchone()
            if row:
                grants = json.loads(row[1])
                _validate(row[0], grants)
                result.update(scope=scope, mode=row[0], permissions=grants)
    return result


def allowed(root, action, *, story=None, run="default"):
    policy = get_policy(root, story=story, run=run)
    if policy["status"] != "running":
        return False
    if action in GRANTS:
        return policy["mode"] == "full-auto" and action in policy["permissions"]
    return action in MODES and MODES.index(action) <= MODES.index(policy["mode"])


def control(root, action, *, run="default"):
    key = _key(root, run)
    with _store(key[0]) as db:
        status, _ = _state(db, key)
        if action not in _TRANSITIONS or status == "stopped" or (action == "resume" and status != "paused"):
            raise ValueError(f"Cannot {action} a {status} run")
        db.execute("INSERT INTO runs(repo, run, status) VALUES (?, ?, ?) "
                   "ON CONFLICT(repo,run) DO UPDATE SET status=excluded.status",
                   (*key, _TRANSITIONS[action]))
        db.execute("INSERT INTO events(repo, run, event) VALUES (?, ?, ?)", (*key, action))


def _checkpoint(data):
    if not isinstance(data, dict) or not data:
        raise ValueError("Expected a nonempty checkpoint object")
    try:
        encoded = json.dumps(data, allow_nan=False)
        if len(encoded) > 65536 or json.loads(encoded) != data:
            raise ValueError("Checkpoint must round-trip within 64 KiB")
    except (TypeError, RecursionError) as exc:
        raise ValueError("Invalid checkpoint") from exc
    return encoded


def save_checkpoint(root, data, *, run="default"):
    key = _key(root, run)
    encoded = _checkpoint(data)
    with _store(key[0]) as db:
        if _state(db, key)[0] != "running":
            raise ValueError("Run is not active")
        db.execute("INSERT INTO runs(repo, run, checkpoint) VALUES (?, ?, ?) "
                   "ON CONFLICT(repo,run) DO UPDATE SET checkpoint=excluded.checkpoint", (*key, encoded))
        db.execute("INSERT INTO events(repo, run, event) VALUES (?, ?, 'checkpoint')", key)


def load_checkpoint(root, *, run="default"):
    key = _key(root, run)
    with _store(key[0]) as db:
        raw = _state(db, key)[1]
    if raw is None:
        return None
    data = json.loads(raw)
    _checkpoint(data)
    return data


def notifications(root, *, run="default"):
    key = _key(root, run)
    with _store(key[0]) as db:
        rows = db.execute("SELECT event, created FROM events WHERE repo=? AND run=? ORDER BY rowid", key)
        return [{"event": event, "utc": stamp} for event, stamp in rows]
