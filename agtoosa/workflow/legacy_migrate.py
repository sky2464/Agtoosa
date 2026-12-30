"""Move a project scaffolded by AgToosa-legacy onto AgToosa (DEV-242, DEV-266).

Dry-run first, then a transaction: every file that will move or change is backed up under
``.agtoosa/migrations/<id>/backup`` with a manifest, so ``revert`` restores the original tree
byte for byte. Nothing is deleted without a copy: legacy command files move under a
``legacy-agtoosa/`` folder and the Master-Plan and specs move (not copy) with their content intact.

Recognised legacy layout (verified against the AgToosa-legacy template and archived specs):
  Docs/Master-Plan.md                        -> docs/Master-Plan.md
  Docs/archived/spec-DEV-*.md                -> docs/specs/
  Docs/archived/testplans/AgToosa_TestPlan-* -> docs/specs/testplans/
  Docs/Context/**                            -> docs/context/
  Docs/agtoosa-*.sh                           -> docs/tools/
  Docs/AgToosa_*.md and other Docs files      -> docs/legacy/
  platform agtoosa-* command files            -> <platform>/legacy-agtoosa/
  agent context files                         -> kept; AgToosa adapter blocks are appended
"""

import datetime
import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.workflow import adapters
from agtoosa.workflow.workflow_skills import COMMAND_MARKER, MANAGED_MARKER

MIGRATIONS = Path(".agtoosa") / "migrations"
CONTEXT_PLATFORMS = ["claude-code", "codex"]
LEGACY_PLATFORM_ROOTS = (".claude", ".cursor", ".gemini", ".github/prompts", ".windsurf/workflows", ".codex")


class MigrateError(ValueError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _legacy_docs_dir(root: Path) -> Optional[Path]:
    for child in root.iterdir():
        if child.is_dir() and child.name.lower() == "docs":
            names = {c.name.lower() for c in child.iterdir()}
            if any(name.startswith("agtoosa_") for name in names) or names & {"master-plan.md", "archived", "context"}:
                return child
    return None


def _is_current(path: Path) -> bool:
    """True for a skill or command file that this version installs."""
    text = path.read_text(encoding="utf-8", errors="ignore")
    return MANAGED_MARKER in text or COMMAND_MARKER in text


def _legacy_command_files(root: Path) -> List[Path]:
    commands: List[Path] = []
    for platform_root in LEGACY_PLATFORM_ROOTS:
        base = root / platform_root
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(base)
            if "legacy-agtoosa" in rel.parts:
                continue
            if any(part.startswith("agtoosa-") for part in rel.parts) and not _is_current(path):
                commands.append(path)
    return commands


def detect(root: Path) -> Dict[str, Any]:
    docs = _legacy_docs_dir(root)
    commands = _legacy_command_files(root)
    return {"legacy_docs": docs.relative_to(root).as_posix() if docs else None,
            "legacy_commands": [c.relative_to(root).as_posix() for c in commands],
            "is_legacy": bool(docs or commands)}


def _same_file(a: Path, b: Path) -> bool:
    try:
        return a.exists() and b.exists() and os.path.samefile(a, b)
    except OSError:
        return False


def _assert_inside(root: Path, path: Path) -> None:
    try:
        root_resolved = root.resolve()
        resolved = path.resolve()
    except OSError as exc:
        raise MigrateError(f"cannot resolve migration path: {path}") from exc
    if resolved != root_resolved and root_resolved not in resolved.parents:
        raise MigrateError(f"refusing path outside workspace root: {path}")


def _docs_target(rel_from_docs: Path, root: Path, src: Path, dest) -> Optional[str]:
    parts = rel_from_docs.parts
    name = rel_from_docs.name
    low = name.lower()
    top = parts[0].lower()

    def place(target: str, fallback: str) -> str:
        return target if _same_file(src, root / target) else dest(fallback)

    if top == "archived":
        rest = Path(*parts[1:])
        if len(parts) >= 3 and parts[1].lower() == "testplans" and low.endswith(".md"):
            target = "docs/specs/testplans/" + name
            return place(target, target)
        if len(parts) == 2 and low.startswith("spec-") and low.endswith(".md"):
            target = "docs/specs/" + name
            return place(target, target)
        target = "docs/legacy/archived/" + rest.as_posix()
        return place(target, target)
    if len(parts) == 1 and low == "master-plan.md":
        target = "docs/Master-Plan.md"
        if (root / target).exists() and not _same_file(src, root / target):
            return dest("docs/legacy/" + name)
        return target
    if top == "context":
        rest = Path(*parts[1:])
        target = "docs/context/" + rest.as_posix()
        return place(target, target)
    if low.startswith("agtoosa-") and low.endswith(".sh"):
        target = "docs/tools/" + name
        return place(target, target)
    target = "docs/legacy/" + rel_from_docs.as_posix()
    return place(target, target)


def plan(root: Path) -> List[Dict[str, str]]:
    """Ordered operations: move src -> dst, or modify path (adapter block injection)."""
    found = detect(root)
    if not found["is_legacy"]:
        raise MigrateError("no AgToosa-legacy files found (Docs/AgToosa_*, Docs/Master-Plan.md, platform agtoosa-* commands)")
    ops: List[Dict[str, str]] = []
    taken = set()

    def dest(path: str) -> str:
        base, n, cand = Path(path), 1, path
        while cand in taken or (root / cand).exists():
            n += 1
            cand = base.with_name(f"{base.stem}-legacy{n}{base.suffix}").as_posix()
        taken.add(cand)
        return cand

    if found["legacy_docs"]:
        docs = root / found["legacy_docs"]
        for src in sorted(p for p in docs.rglob("*") if p.is_file()):
            _assert_inside(root, src)
            rel = src.relative_to(root)
            target = _docs_target(src.relative_to(docs), root, src, dest)
            if target is None or target == rel.as_posix() or _same_file(src, root / target):
                continue
            if target == "docs/Master-Plan.md":
                taken.add(target)
            ops.append({"op": "move", "src": rel.as_posix(), "dst": target})
    for cmd in found["legacy_commands"]:
        cmd_path = Path(cmd)
        _assert_inside(root, root / cmd_path)
        platform_root = next(r for r in LEGACY_PLATFORM_ROOTS if cmd_path.as_posix().startswith(r + "/"))
        sub = cmd_path.relative_to(platform_root)
        ops.append({"op": "move", "src": cmd, "dst": dest(f"{platform_root}/legacy-agtoosa/{sub.as_posix()}")})
    for pid in CONTEXT_PLATFORMS:
        f = adapters.PLATFORMS[pid]["file"]
        if not any(o["op"] == "modify" and o["dst"] == f for o in ops):
            ops.append({"op": "modify" if (root / f).exists() else "create", "src": "", "dst": f, "platform": pid})
    return ops


def _snapshot(root: Path) -> Dict[str, str]:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(root).parts and MIGRATIONS.parts[0:2] != p.relative_to(root).parts[0:2]:
            out[p.relative_to(root).as_posix()] = _sha(p)
    return out


def apply(root: Path) -> Dict[str, Any]:
    ops = plan(root)
    mid = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    tx = root / MIGRATIONS / mid
    backup = tx / "backup"
    before = _snapshot(root)
    manifest: Dict[str, Any] = {"id": mid, "ops": [], "created_files": [], "created_dirs": []}
    created_dirs = set()

    def ensure_dir(path: Path) -> None:
        missing = []
        cur = path
        while not cur.exists():
            missing.append(cur)
            cur = cur.parent
        for d in reversed(missing):
            d.mkdir()
            created_dirs.add(d.relative_to(root).as_posix())

    def save_original(rel: str) -> None:
        target = backup / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, target)

    for op in ops:
        rec = dict(op)
        if op["op"] == "move":
            _assert_inside(root, root / op["src"])
            _assert_inside(root, root / op["dst"])
            save_original(op["src"])
            rec["sha"] = _sha(root / op["src"])
            ensure_dir((root / op["dst"]).parent)
            shutil.move(str(root / op["src"]), str(root / op["dst"]))
            manifest["created_files"].append(op["dst"])
        else:
            if op["op"] == "modify":
                save_original(op["dst"])
                rec["sha_before"] = _sha(root / op["dst"])
            else:
                ensure_dir((root / op["dst"]).parent)
                manifest["created_files"].append(op["dst"])
            adapters.install(root, [op["platform"]], journal=False)
            rec["sha_after"] = _sha(root / op["dst"])
        manifest["ops"].append(rec)
    manifest["created_dirs"] = sorted(created_dirs, key=lambda d: -d.count("/"))
    after = _snapshot(root)
    lost = [rel for rel, sha in before.items()
            if not any(o["op"] == "move" and o["src"] == rel and after.get(o["dst"]) == sha for o in manifest["ops"])
            and after.get(rel) != sha and not (backup / rel).is_file()]
    manifest["data_lost"] = lost
    tx.mkdir(parents=True, exist_ok=True)
    (tx / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"id": mid, "operations": len(ops), "moved": sum(o["op"] == "move" for o in ops), "data_lost": lost,
            "backup": backup.relative_to(root).as_posix()}


def _manifest(root: Path, mid: str) -> Dict[str, Any]:
    path = root / MIGRATIONS / mid / "manifest.json"
    if not path.is_file():
        raise MigrateError(f"no migration '{mid}'")
    return json.loads(path.read_text(encoding="utf-8"))


def list_migrations(root: Path) -> List[str]:
    base = root / MIGRATIONS
    return sorted(p.name for p in base.iterdir() if (p / "manifest.json").is_file()) if base.is_dir() else []


def revert(root: Path, mid: str, force: bool = False) -> Dict[str, Any]:
    m = _manifest(root, mid)
    backup = root / MIGRATIONS / mid / "backup"
    changed = []
    for op in m["ops"]:
        cur = root / op["dst"]
        expect = op.get("sha") or op.get("sha_after")
        if not cur.is_file() or _sha(cur) != expect:
            changed.append(op["dst"])
    if changed and not force:
        raise MigrateError("these files changed since the migration, so reverting would lose edits: "
                           + ", ".join(changed) + ". Re-run with --force to restore the originals anyway.")
    for op in m["ops"]:
        cur = root / op["dst"]
        if op["op"] in ("move", "create") and cur.exists():
            cur.unlink()
    for op in m["ops"]:
        rel = op["src"] if op["op"] == "move" else op["dst"]
        if op["op"] in ("move", "modify"):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup / rel, root / rel)
    for d in m["created_dirs"]:
        try:
            (root / d).rmdir()
        except OSError:
            pass
    shutil.rmtree(root / MIGRATIONS / mid)
    for leftover in (root / MIGRATIONS, root / ".agtoosa"):
        try:
            leftover.rmdir()  # only if we created it and it is empty again
        except OSError:
            pass
    return {"id": mid, "restored": len(m["ops"])}
