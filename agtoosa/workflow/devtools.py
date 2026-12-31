"""Small framework tools: keep-awake, isolated test home, stack checks, architecture map, type-check hook,
add-on loading, cross-tool parity and dropped-story detection (DEV-186, 189, 191, 192, 193, 194, 195, 196)."""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from agtoosa.core import agent_rules as ar
from agtoosa.core import untrusted
from agtoosa.core.findings import Finding
from agtoosa.workflow import adapters as ad
from agtoosa.workflow import plan_health as ph


class ToolError(ValueError):
    pass


# ---- DEV-196 keep awake -------------------------------------------------------------------------

def usable_tool(name: str) -> Optional[str]:
    """Path of the tool if it exists and works here (systemd-inhibit needs a session bus, which containers lack)."""
    path = shutil.which(name)
    if path and name == "systemd-inhibit":
        try:
            if subprocess.run([path, "--what=idle:sleep", "true"], capture_output=True, timeout=5).returncode != 0:
                return None
        except (OSError, subprocess.TimeoutExpired):
            return None
    return path


def keep_awake_argv(argv: List[str], system: Optional[str] = None, which: Callable[[str], Optional[str]] = usable_tool) -> Tuple[List[str], Optional[str]]:
    """The command wrapped in the platform's sleep inhibitor, or unchanged with None when none is available."""
    if not argv:
        raise ToolError("a command is required")
    system = system or platform.system()
    if system == "Darwin" and which("caffeinate"):
        return ["caffeinate", "-i", *argv], "caffeinate"
    if system == "Linux" and which("systemd-inhibit"):
        return ["systemd-inhibit", "--what=idle:sleep", "--who=agtoosa", "--why=long agent run", *argv], "systemd-inhibit"
    return list(argv), None


# ---- DEV-186 isolated test home -----------------------------------------------------------------

HOME_KEYS = ("HOME", "USERPROFILE", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME")


def isolated_env(base: Dict[str, str], home: Path) -> Dict[str, str]:
    env = untrusted.credential_free_env(base)
    env.update({"HOME": str(home), "USERPROFILE": str(home), "XDG_CONFIG_HOME": str(home / ".config"), "XDG_DATA_HOME": str(home / ".local/share"),
                "XDG_CACHE_HOME": str(home / ".cache"), "XDG_STATE_HOME": str(home / ".local/state"), "AGTOOSA_ISOLATED_HOME": "1"})
    return env


def run_isolated(argv: List[str], cwd: Optional[Path] = None, base_env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Run a command with a throwaway home directory that is removed afterwards. The real home is never exposed."""
    if not argv:
        raise ToolError("a command is required")
    with tempfile.TemporaryDirectory(prefix="agtoosa-home-") as tmp:
        env = isolated_env(dict(os.environ if base_env is None else base_env), Path(tmp))
        proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return {"exit_code": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr, "home": tmp}


# ---- DEV-193 stack-aware package checks and notes placement -------------------------------------

LOCKS = {"package-lock.json": "npm", "yarn.lock": "yarn", "pnpm-lock.yaml": "pnpm", "bun.lockb": "bun", "bun.lock": "bun",
         "poetry.lock": "poetry", "uv.lock": "uv", "Pipfile.lock": "pipenv"}
NOTES_AT_ROOT = re.compile(r"(?i)^(notes?|todo|scratch|ideas|brainstorm|worklog)[\w .-]*\.(md|txt)$")
NOTES_HOME = "docs/notes"


def stack_findings(root: Path) -> List[Finding]:
    out: List[Finding] = []
    found = {name: mgr for name, mgr in LOCKS.items() if (root / name).is_file()}
    js = {m for n, m in found.items() if m in ("npm", "yarn", "pnpm", "bun")}
    py = {m for n, m in found.items() if m in ("poetry", "uv", "pipenv")}
    for group, label in ((js, "JavaScript"), (py, "Python")):
        if len(group) > 1:
            out.append(Finding("AGT-STACK-MULTILOCK", "error", f"{label} lockfiles from different package managers: {', '.join(sorted(group))}", help="keep one"))
    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
        except ValueError:
            data = {}
            out.append(Finding("AGT-STACK-MANIFEST", "error", "package.json is not valid JSON", "package.json"))
        declared = str(data.get("packageManager", "")).split("@")[0]
        if declared and js and declared not in js:
            out.append(Finding("AGT-STACK-MANAGER", "warning", f"packageManager says {declared} but the lockfile is for {', '.join(sorted(js))}", "package.json"))
        if (data.get("dependencies") or data.get("devDependencies")) and not js:
            out.append(Finding("AGT-STACK-NOLOCK", "warning", "package.json has dependencies but no lockfile", "package.json", help="commit one lockfile"))
    if (root / "Cargo.toml").is_file() and not (root / "Cargo.lock").is_file():
        out.append(Finding("AGT-STACK-NOLOCK", "warning", "Cargo.toml without Cargo.lock", "Cargo.toml"))
    if (root / "go.mod").is_file() and not (root / "go.sum").is_file() and "require" in (root / "go.mod").read_text(encoding="utf-8", errors="replace"):
        out.append(Finding("AGT-STACK-NOLOCK", "warning", "go.mod requires modules but go.sum is missing", "go.mod"))
    for entry in sorted(root.iterdir()) if root.is_dir() else []:
        if entry.is_file() and NOTES_AT_ROOT.match(entry.name):
            out.append(Finding("AGT-NOTES-PLACEMENT", "info", f"workspace note '{entry.name}' sits at the repository root", entry.name, help=f"move it under {NOTES_HOME}/"))
    return out


# ---- DEV-194 architecture map check -------------------------------------------------------------

MAP_FILE = Path("docs") / "architecture-map.md"
MAP_ENTRY = re.compile(r"^- `([^`]+)`")


def map_modules(root: Path, package: str = "agtoosa") -> List[str]:
    base = root / package
    if not base.is_dir():
        return []
    return sorted(p.relative_to(root).as_posix() for p in base.rglob("*.py") if p.name != "__init__.py" and "__pycache__" not in p.parts)


def map_entries(root: Path) -> Dict[str, str]:
    path = root / MAP_FILE
    if not path.is_file():
        return {}
    out: Dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = MAP_ENTRY.match(line)
        if m:
            out[m.group(1)] = line[m.end():].lstrip(" —-")
    return out


def map_findings(root: Path) -> List[Finding]:
    if not (root / MAP_FILE).is_file():
        return [Finding("AGT-MAP-MISSING", "error", f"{MAP_FILE} does not exist", help="run `agtoosa arch-map init`")]
    have, entries = set(map_modules(root)), map_entries(root)
    out = [Finding("AGT-MAP-UNMAPPED", "error", f"{m} is not in the architecture map", m, help="run `agtoosa arch-map init --update`") for m in sorted(have - set(entries))]
    out += [Finding("AGT-MAP-STALE", "error", f"{m} is in the map but does not exist", str(MAP_FILE)) for m in sorted(set(entries) - have)]
    return out


def map_text(root: Path) -> str:
    old = map_entries(root)
    lines = ["# Architecture map", "", "Every module of the framework with its purpose. `agtoosa arch-map check` fails when this drifts from the code.", ""]
    current = None
    for m in map_modules(root):
        pkg = "/".join(m.split("/")[:-1])
        if pkg != current:
            lines += ["", f"## {pkg}", ""]
            current = pkg
        doc = old.get(m)
        if not doc:
            try:
                first = (root / m).read_text(encoding="utf-8").lstrip().split('"""')
                doc = first[1].strip().splitlines()[0] if len(first) > 1 and first[0] == "" else "TODO: describe"
            except OSError:
                doc = "TODO: describe"
        lines.append(f"- `{m}` — {doc}")
    return "\n".join(lines).strip() + "\n"


# ---- DEV-195 optional external type-safety hook -------------------------------------------------

TYPECHECK = Path(".agtoosa") / "typecheck.json"


def typecheck(root: Path, files: List[str], runner: Callable[..., Any] = subprocess.run, which: Callable[[str], Optional[str]] = shutil.which) -> Dict[str, Any]:
    cfg_path = root / TYPECHECK
    cfg: Dict[str, Any] = {}
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ToolError(f"{TYPECHECK} is not valid JSON: {exc}") from exc
    if not cfg.get("enabled"):
        return {"status": "off", "detail": f"off by default; opt in with {{\"enabled\": true, \"command\": [...]}} in {TYPECHECK}"}
    cmd = cfg.get("command")
    if not isinstance(cmd, list) or not cmd or not all(isinstance(c, str) for c in cmd):
        raise ToolError("command must be a non-empty list of strings (no shell)")
    if which(cmd[0]) is None:
        return {"status": "missing", "detail": f"'{cmd[0]}' is not installed; the hook is skipped, not failed"}
    proc = runner([*cmd, *files], cwd=root, capture_output=True, text=True, timeout=int(cfg.get("timeout", 120)))
    return {"status": "pass" if proc.returncode == 0 else "fail", "exit_code": proc.returncode,
            "detail": ((proc.stdout or "") + (proc.stderr or "")).strip()[-2000:]}


# ---- DEV-191 connectors and add-ons load only when needed ---------------------------------------

ADDONS = Path(".agtoosa") / "addons.json"


def addons_to_load(root: Path, command: str) -> Dict[str, Any]:
    """Add-ons whose ``when`` lists the command (or "*"). Everything else stays unloaded."""
    path = root / ADDONS
    if not path.is_file():
        return {"load": [], "skipped": []}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        items = doc["addons"]
        if not isinstance(items, dict):
            raise TypeError
    except (ValueError, KeyError, TypeError) as exc:
        raise ToolError(f"{ADDONS} must be {{\"addons\": {{name: {{\"when\": [commands]}}}}}}") from exc
    load, skipped = [], []
    for name in sorted(items):
        when = items[name].get("when", []) if isinstance(items[name], dict) else []
        (load if "*" in when or command in when else skipped).append(name)
    return {"load": load, "skipped": skipped}


# ---- DEV-192 same behaviour across AI tools -----------------------------------------------------

def parity(root: Path) -> Dict[str, Any]:
    """Compare the managed rules block in every installed adapter file with what a fresh install writes."""
    expected = hashlib.sha256(ar.AGENT_INSTRUCTIONS_BODY.encode()).hexdigest()[:12]
    seen: Dict[str, Dict[str, Any]] = {}
    for pid, spec in ad.PLATFORMS.items():
        f = root / spec["file"]
        if spec["file"] in seen or not f.is_file():
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        a, b = text.find(ar.RULES_START_TAG), text.find(ar.RULES_END_TAG)
        if a < 0 or b < 0:
            # A CLAUDE.md that imports AGENTS.md gets the block from there, which is checked on its own.
            if spec["file"] == "CLAUDE.md" and ar.imports_agents(f) and (root / "AGENTS.md").is_file():
                continue
            seen[spec["file"]] = {"platform": pid, "state": "no managed block"}
            continue
        block = text[a:b + len(ar.RULES_END_TAG)]
        same = hashlib.sha256(block.encode()).hexdigest()[:12] == expected
        seen[spec["file"]] = {"platform": pid, "state": "same" if same else "differs"}
    bad = [f for f, v in seen.items() if v["state"] != "same"]
    return {"expected": expected, "files": seen, "consistent": not bad, "needs_update": sorted(bad)}


# ---- DEV-189 plan integrity: nothing drops ------------------------------------------------------

def dropped_stories(root: Path, ref: str) -> List[str]:
    """Story ids that were in the Master-Plan at ``ref`` but are gone now without a Done spec."""
    if not re.match(r"^[\w./~^@{}-]{1,100}$", ref) or ref.startswith("-"):
        raise ToolError("ref must be a git ref")
    old = ph._git(root, "show", f"{ref}:docs/Master-Plan.md")
    if old is None:
        raise ToolError(f"cannot read docs/Master-Plan.md at {ref}")
    ids_old = set(re.findall(r"\bDEV-\d{3,}[a-z]?\b", old))
    cur = root / "docs" / "Master-Plan.md"
    ids_now = set(re.findall(r"\bDEV-\d{3,}[a-z]?\b", cur.read_text(encoding="utf-8"))) if cur.is_file() else set()
    gone = ids_old - ids_now
    done = set()
    for sid in gone:
        for spec in (root / "docs" / "specs").glob(f"spec-{sid}*.md"):
            if "✅ Done" in spec.read_text(encoding="utf-8", errors="replace")[:600]:
                done.add(sid)
    return sorted(gone - done)
