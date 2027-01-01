"""``agtoosa doctor`` (DEV-253): one health check for install, hooks, graph, adapters and state.

Statuses: ``ok``, ``info`` (nothing wrong, a suggestion), ``warn`` (works but degraded) and ``fail``
(broken). A check that fails or warns always carries a ``fix``. The JSON shape is documented in
docs/doctor.md. Doctor never changes anything; ``migrate_state`` is a separate, explicit step that
refuses to touch state written by a newer AgToosa.
"""

import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

from agtoosa import __version__
from agtoosa.core import agent_rules as ar
from agtoosa.graph.store import GraphStore
from agtoosa.parser.scanner import scan_workspace
from agtoosa.security import policy as pol
from agtoosa.workflow import adapters, command_log, hook_guard, instruction_audit, project_layout, setup_transactions

SCHEMA = 1
GUARD_STALE_SECONDS = 24 * 3600


def _c(cid: str, status: str, message: str, fix: str = "") -> Dict[str, str]:
    return {"id": cid, "status": status, "message": message, "fix": fix}


def check_python(root: Path) -> Dict[str, str]:
    v = sys.version_info
    if v < (3, 11):
        return _c("python", "fail", f"Python {v.major}.{v.minor} is too old", "install Python 3.11 or newer")
    return _c("python", "ok", f"Python {v.major}.{v.minor}.{v.micro}")


def check_install(root: Path) -> Dict[str, str]:
    found = []
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(directory) / "agtoosa"
        if directory and candidate.is_file() and os.access(candidate, os.X_OK):
            real = str(candidate.resolve())
            if real not in found:
                found.append(real)
    if len(found) > 1:
        return _c("install", "warn", f"{len(found)} different `agtoosa` executables on PATH: {', '.join(found)}",
                  "remove all but one so every shell and hook runs the same version")
    if not found:
        return _c("install", "info", f"version {__version__}; no `agtoosa` executable on PATH (running as a module)",
                  "install it with `pip install .` so hooks can call `agtoosa`")
    return _c("install", "ok", f"version {__version__} at {found[0]}")


def check_hooks(root: Path) -> Dict[str, str]:
    if hook_guard.claude_hooks_installed(root):
        return _c("hooks", "ok", "Claude Code PreToolUse guard hook is installed")
    return _c("hooks", "info", "Claude Code PreToolUse guard hook is not installed", "run `agtoosa hook install`")


def check_git_hooks(root: Path) -> Dict[str, str]:
    if not (root / ".git").exists():
        return _c("git_hooks", "info", "not a git repository")
    from agtoosa.watcher.hooks import get_git_hooks_status
    status = get_git_hooks_status(root)
    missing = [h for h, ok in status.items() if not ok]
    if missing:
        return _c("git_hooks", "info", f"git hooks not installed: {', '.join(missing)}", "run `agtoosa guard --install-hooks`")
    return _c("git_hooks", "ok", "git hooks installed")


def check_guard(root: Path) -> Dict[str, str]:
    cache = root / ".agtoosa" / "guard_status.json"
    if not cache.is_file():
        return _c("guard", "ok", "no guard daemon cache (daemon not in use)")
    age = time.time() - cache.stat().st_mtime
    if age > GUARD_STALE_SECONDS:
        return _c("guard", "info", f"guard status is {int(age // 3600)} hours old", "run `agtoosa guard` or restart `agtoosa guard --daemon`")
    return _c("guard", "ok", "guard status is recent")


def check_graph(root: Path) -> Dict[str, str]:
    db = root / ".agtoosa" / "graph.db"
    if not db.is_file():
        return _c("graph", "warn", "no knowledge graph yet", "run `agtoosa graph build`")
    store = GraphStore(db)
    recorded = store.get_fingerprints()
    import hashlib
    current: Dict[str, str] = {}
    for path in scan_workspace(root):
        try:
            current[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            continue
    changed = [p for p, h in current.items() if recorded.get(p) != h]
    gone = [p for p in recorded if p not in current]
    if changed or gone:
        return _c("graph", "warn", f"graph is stale: {len(changed)} new or changed and {len(gone)} removed file(s)", "run `agtoosa graph build`")
    return _c("graph", "ok", f"graph is current ({len(recorded)} files)")


def check_adapters(root: Path) -> Dict[str, str]:
    broken, outdated, installed = [], [], 0
    seen = set()
    for pid, spec in adapters.PLATFORMS.items():
        if spec["file"] in seen:
            continue
        seen.add(spec["file"])
        path = root / spec["file"]
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if ar.RULES_START_TAG not in text and ar.RULES_END_TAG not in text:
            continue
        installed += 1
        if text.count(ar.RULES_START_TAG) != 1 or text.count(ar.RULES_END_TAG) != 1 or text.index(ar.RULES_START_TAG) > text.index(ar.RULES_END_TAG):
            broken.append(spec["file"])
        elif ar.AGENT_INSTRUCTIONS_BODY not in text:
            outdated.append(spec["file"])
    if broken:
        return _c("adapters", "fail", f"damaged AgToosa rules block in {', '.join(broken)}", "delete the block markers and run `agtoosa agent-init`")
    if outdated:
        return _c("adapters", "warn", f"outdated rules in {', '.join(outdated)}", "run `agtoosa agent-init` to refresh them")
    if not installed:
        return _c("adapters", "info", "no agent adapter files installed", "run `agtoosa agent-init`")
    return _c("adapters", "ok", f"{installed} adapter file(s) current")


def check_dispatch(root: Path) -> Dict[str, str]:
    """Dispatch config health plus safe presets for detected AI CLI tools."""
    from agtoosa.workflow import onboard as ob
    path = root / ob.DISPATCH_FILE
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return _c("dispatch", "warn", f"{ob.DISPATCH_FILE.as_posix()} is not valid JSON",
                      f"fix or remove {ob.DISPATCH_FILE.as_posix()}")
        adapters = data.get("adapters") if isinstance(data, dict) else None
        if not isinstance(adapters, dict) or not adapters:
            return _c("dispatch", "warn", f"{ob.DISPATCH_FILE.as_posix()} has no adapters",
                      f"run `agtoosa onboard --dispatch-preset <tool>`")
        for name, spec in adapters.items():
            argv = (spec or {}).get("argv") if isinstance(spec, dict) else None
            bad = ob.unsafe_flags(argv) if isinstance(argv, list) else []
            if bad:
                return _c("dispatch", "fail", f"adapter '{name}' uses unsafe flag(s): {', '.join(bad)}",
                          "remove flags that turn off the tool's permission checks; Agtoosa presets never add them")
        return _c("dispatch", "ok", f"dispatch configured (default: {data.get('default') or next(iter(adapters))})")
    detected = ob.detect_dispatch_tools()
    if detected:
        names = ", ".join(f"{d['tool']} ({d['binary']})" for d in detected)
        return _c("dispatch", "info", f"AI CLI tool(s) detected: {names}",
                  f"run `agtoosa onboard --dispatch-preset {detected[0]['tool']}` to write a safe preset")
    return _c("dispatch", "info", "no supported AI CLI tools detected on PATH",
              "install claude, codex, gemini or opencode, then run `agtoosa onboard`")


JSON_STATE = {"docs/plan/plan.json": 1, "docs/maintainer/state.json": 1}


def _json_state_versions(root: Path) -> List[Tuple[str, Any, int]]:
    out = []
    for rel, supported in JSON_STATE.items():
        f = root / rel
        if f.is_file():
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                out.append((rel, "damaged", supported))
                continue
            out.append((rel, data.get("version", 0) if isinstance(data, dict) else "damaged", supported))
    return out


def check_state(root: Path) -> Dict[str, str]:
    problems, newer = [], []
    db = root / ".agtoosa" / "graph.db"
    if db.is_file():
        try:
            version = int(GraphStore(db).get_metadata("schema_version") or 0)
            if version > GraphStore.SCHEMA_VERSION:
                newer.append(f"graph schema {version} (this AgToosa supports {GraphStore.SCHEMA_VERSION})")
        except Exception as exc:  # unreadable database
            problems.append(f"graph.db unreadable ({type(exc).__name__})")
    for rel, version, supported in _json_state_versions(root):
        if version == "damaged":
            problems.append(f"{rel} unreadable")
        elif isinstance(version, int) and version > supported:
            newer.append(f"{rel} version {version} (supports {supported})")
    policy_file = root / pol.POLICY_FILE
    if policy_file.is_file():
        try:
            version = pol.parse_yaml(policy_file.read_text(encoding="utf-8")).get("version", 0)
            if isinstance(version, int) and version > pol.CURRENT_VERSION:
                newer.append(f"policy version {version} (supports {pol.CURRENT_VERSION})")
            else:
                pol.load(root)
        except pol.PolicyError as exc:
            problems.append(f"policy.yml invalid: {exc}")
    if newer:
        return _c("state", "fail", "state was written by a newer AgToosa: " + "; ".join(newer), "upgrade AgToosa; do not run migrations on this state")
    if problems:
        return _c("state", "fail", "; ".join(problems), "fix or recreate the file named above")
    return _c("state", "ok", "state files readable and at supported versions")


def check_writable(root: Path) -> Dict[str, str]:
    target = root / ".agtoosa"
    try:
        target.mkdir(exist_ok=True)
        probe = target / ".doctor-probe"
        probe.write_text("x", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return _c("writable", "fail", f".agtoosa is not writable ({type(exc).__name__})", "fix the directory permissions")
    return _c("writable", "ok", ".agtoosa is writable")


def check_key(root: Path) -> Dict[str, str]:
    from agtoosa.security import approvals
    key = approvals._key_path()
    if not key.is_file():
        return _c("approval_key", "ok", "no approval signing key yet (created on the first approval)")
    if os.name == "nt":
        return _c("approval_key", "info", "approval key permissions are not checked on Windows; keep it in your own user profile")
    mode = key.stat().st_mode & 0o777
    if mode & 0o077:
        return _c("approval_key", "warn", f"approval key is readable by others (mode {oct(mode)})", f"run `chmod 600 {key}`")
    return _c("approval_key", "ok", "approval key permissions are private")


def check_setup(root: Path) -> Dict[str, str]:
    rows = setup_transactions.transactions(root)
    if rows and rows[0]["state"] != setup_transactions.DONE:
        return _c("setup", "warn", f"the last setup run did not finish ({rows[0]['state']})",
                  f"run `agtoosa setup` again, or put the files back with `agtoosa setup transaction recover {rows[0]['id']}`")
    return _c("setup", "ok", f"{len(rows)} setup run(s) can be taken back" if rows else "no setup run is recorded")


def check_instructions(root: Path) -> Dict[str, str]:
    try:
        problems = instruction_audit.audit(root)
    except OSError as exc:
        return _c("instructions", "info", f"instruction files could not be read: {exc}")
    if not problems:
        return _c("instructions", "ok", f"{len(instruction_audit.instruction_files(root))} agent instruction file(s), no problems")
    shown = "; ".join(p["text"] for p in problems[:5])
    more = f" (+{len(problems) - 5} more)" if len(problems) > 5 else ""
    return _c("instructions", "warn", f"{len(problems)} problem(s): {shown}{more}", "edit the named instruction files; doctor never changes them")


def check_docs_case(root: Path) -> Dict[str, str]:
    renames = project_layout.wrong_case(root)
    if renames:
        from agtoosa.workflow import case_repair
        try:
            pairs, links = case_repair.plan(root)
            stale = case_repair.references(root, pairs, links)[0]
            risk = f"{len(links)} document(s) need link updates, {len(stale)} line(s) name the old folder (agtoosa migrate legacy lists them)"
        except (ValueError, OSError) as exc:
            risk = str(exc)
        return _c("docs_case", "warn", project_layout.case_problem(renames) + "; " + risk, project_layout.case_fix(renames))
    return _c("docs_case", "ok", "git tracks docs/ in the case Agtoosa uses")


def check_old_hooks(root: Path) -> Dict[str, str]:
    from agtoosa.workflow import hook_repair
    removed, kept, _ = hook_repair.inspect(root)
    kept = kept + hook_repair.codex(root)
    if not removed and not kept:
        return _c("old_hooks", "ok", "no hook commands from an older AgToosa")
    shown = [f"can be removed: {note}" for note in removed] + [f"stays: {note}" for note in kept]
    fix = ["`agtoosa migrate legacy` previews the removal"] if removed else []
    fix += ["check the ones that stay by hand; they never block the migration"] if kept else []
    return _c("old_hooks", "warn", f"{len(shown)} finding(s) about hooks from an older AgToosa in .claude/settings.json or .codex/hooks.json: {'; '.join(shown)}", "; ".join(fix))


def check_commands(root: Path) -> Dict[str, str]:
    failed = command_log.failed_commands(root)
    if not failed:
        return _c("commands", "ok", "no recorded command ended in an error")
    shown = "; ".join(f"`agtoosa {e['command']}` at {e.get('at')}" for e in failed[-3:])
    return _c("commands", "info", f"last run ended in an error: {shown}", "run it again to see the message")


CHECKS: List[Callable[[Path], Dict[str, str]]] = [
    check_python, check_install, check_hooks, check_git_hooks, check_guard, check_graph, check_adapters,
    check_dispatch, check_state, check_writable, check_key, check_instructions, check_docs_case, check_old_hooks,
    check_commands, check_setup,
]


def run(root: Path) -> Dict[str, Any]:
    results = [fn(root) for fn in CHECKS]
    summary = {s: sum(1 for r in results if r["status"] == s) for s in ("ok", "info", "warn", "fail")}
    return {"schema": SCHEMA, "agtoosa_version": __version__, "workspace": str(root), "checks": results,
            "summary": summary, "healthy": summary["fail"] == 0}


def migrate_state(root: Path) -> List[str]:
    """Upgrade old state in place. Refuses when any state is from a newer version."""
    state = check_state(root)
    if state["status"] == "fail" and "newer AgToosa" in state["message"]:
        raise ValueError("refusing to migrate: " + state["message"])
    actions = []
    for rel, version, supported in _json_state_versions(root):
        if version == 0:
            f = root / rel
            f.with_suffix(".json.bak").write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
            data = json.loads(f.read_text(encoding="utf-8"))
            data["version"] = supported
            f.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            actions.append(f"{rel} stamped with schema version {supported}")
    policy_file = root / pol.POLICY_FILE
    if policy_file.is_file():
        data = pol.parse_yaml(policy_file.read_text(encoding="utf-8"))
        migrated, steps = pol.migrate(data)
        if steps:
            policy_file.with_suffix(".yml.bak").write_text(policy_file.read_text(encoding="utf-8"), encoding="utf-8")
            policy_file.write_text(pol.dump_yaml(migrated), encoding="utf-8")
            actions.append(f"policy.yml migrated from version {steps[0]} to {pol.CURRENT_VERSION}")
    return actions
