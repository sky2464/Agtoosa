"""Move a project scaffolded by AgToosa-legacy onto AgToosa (DEV-242).

Dry-run first, then a transaction: every file that will move or change is backed up under
``.agtoosa/migrations/<id>/backup`` with a manifest, so ``revert`` restores the original tree
byte for byte. Nothing is deleted without a copy: user-edited legacy command files are kept in
``.claude/commands/legacy-agtoosa/`` and the Master-Plan and specs move (not copy) with their content intact.

Recognised legacy layout (assumption, documented in docs/legacy-migration.md):
  Docs/AgToosa_*Plan*.md           -> docs/Master-Plan.md
  Docs/AgToosa_Specs/** or Docs/AgToosa_*Spec*.md -> docs/specs/
  Docs/AgToosa_* (anything else)   -> docs/legacy/
  .claude/commands/agtoosa-*.md    -> .claude/commands/legacy-agtoosa/
  agent context files              -> kept; AgToosa adapter blocks are appended
"""

import datetime
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.workflow import adapters

MIGRATIONS = Path(".agtoosa") / "migrations"
CONTEXT_PLATFORMS = ["claude-code", "codex"]


class MigrateError(ValueError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _legacy_docs_dir(root: Path) -> Optional[Path]:
    for child in root.iterdir():
        if child.is_dir() and child.name.lower() == "docs" and any(c.name.lower().startswith("agtoosa_") for c in child.iterdir()):
            return child
    return None


def detect(root: Path) -> Dict[str, Any]:
    docs = _legacy_docs_dir(root)
    commands = sorted((root / ".claude" / "commands").glob("agtoosa-*.md")) if (root / ".claude" / "commands").is_dir() else []
    return {"legacy_docs": str(docs.relative_to(root)) if docs else None,
            "legacy_commands": [str(c.relative_to(root)) for c in commands],
            "is_legacy": bool(docs or commands)}


def plan(root: Path) -> List[Dict[str, str]]:
    """Ordered operations: move src -> dst, or modify path (adapter block injection)."""
    found = detect(root)
    if not found["is_legacy"]:
        raise MigrateError("no AgToosa-legacy files found (Docs/AgToosa_*, .claude/commands/agtoosa-*.md)")
    ops: List[Dict[str, str]] = []
    taken = set()

    def dest(path: str) -> str:
        base, n, cand = Path(path), 1, path
        while cand in taken or (root / cand).exists():
            n += 1
            cand = str(base.with_name(f"{base.stem}-legacy{n}{base.suffix}"))
        taken.add(cand)
        return cand

    if found["legacy_docs"]:
        docs = root / found["legacy_docs"]
        for src in sorted(p for p in docs.rglob("*") if p.is_file()):
            rel = src.relative_to(root)
            top = src.relative_to(docs).parts[0].lower()
            name = src.name.lower()
            if "plan" in name and top.startswith("agtoosa_") and src.parent == docs and src.suffix == ".md":
                target = "docs/Master-Plan.md"
                if (root / target).exists() or target in taken:
                    target = dest("docs/legacy/" + src.name)  # never overwrite an existing plan
                else:
                    taken.add(target)
            elif top.startswith("agtoosa_") and ("spec" in top or "spec" in name) and src.suffix == ".md":
                target = dest("docs/specs/" + src.name)
            else:
                target = dest("docs/legacy/" + str(src.relative_to(docs)))
            ops.append({"op": "move", "src": str(rel), "dst": target})
    for cmd in found["legacy_commands"]:
        ops.append({"op": "move", "src": cmd, "dst": dest(".claude/commands/legacy-agtoosa/" + Path(cmd).name)})
    for pid in CONTEXT_PLATFORMS:
        f = adapters.PLATFORMS[pid]["file"]
        if not any(o["op"] == "modify" and o["dst"] == f for o in ops):
            ops.append({"op": "modify" if (root / f).exists() else "create", "src": "", "dst": f, "platform": pid})
    return ops


def _snapshot(root: Path) -> Dict[str, str]:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(root).parts and MIGRATIONS.parts[0:2] != p.relative_to(root).parts[0:2]:
            out[str(p.relative_to(root))] = _sha(p)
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
            created_dirs.add(str(d.relative_to(root)))

    def save_original(rel: str) -> None:
        target = backup / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, target)

    for op in ops:
        rec = dict(op)
        if op["op"] == "move":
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
            "backup": str((backup).relative_to(root))}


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
