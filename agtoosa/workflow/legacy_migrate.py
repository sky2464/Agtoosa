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
import subprocess
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.workflow import adapters
from agtoosa.workflow.workflow_skills import COMMAND_MARKER, MANAGED_MARKER

MIGRATIONS = Path(".agtoosa") / "migrations"
CONTEXT_PLATFORMS = ["claude-code", "codex"]
LEGACY_PLATFORM_ROOTS = (".claude", ".cursor", ".gemini", ".github/prompts", ".windsurf/workflows", ".codex")


UNSAFE_FIX = "replace the link with a real file or folder inside the project"


class MigrateError(ValueError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _legacy_docs_dir(root: Path) -> Optional[Path]:
    for child in root.iterdir():
        if child.is_dir() and child.name.lower() == "docs":
            _assert_inside(root, child)
            names = {c.name.lower() for c in child.iterdir()}
            if any(name.startswith(("agtoosa_", "agtoosa-")) for name in names) or names & {"master-plan.md", "archived", "context", "legacy", "specs"}:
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
        _assert_inside(root, base)
        folders = [base] if "/" in platform_root else [base / part for part in ("commands", "skills", "prompts")]
        for folder in folders:
            _assert_inside(root, folder)
        for path in sorted(p for folder in folders for p in folder.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(base)
            if "legacy-agtoosa" in rel.parts:
                continue
            if any(part.startswith("agtoosa-") for part in rel.parts) and path.suffix in {".md", ".toml"}:
                _assert_inside(root, path)
                if not _is_current(path):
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
    if not path.is_relative_to(root) or ".." in path.relative_to(root).parts:
        raise MigrateError(f"unsafe migration path: {path}")
    for part in path.relative_to(root).parts:
        root = root / part
        if root.is_symlink() or part.casefold() == ".git":
            raise MigrateError(f"unsafe migration path: {path}")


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
    if len(parts) == 1 and low.startswith("agtoosa_"):
        return dest("docs/legacy/" + name)
    return None


def _build(root: Path, *, convert_ids=False, keep_legacy_ids=False, skip_case_fix=False, keep_legacy_hooks=False,
           rewrite_refs=False, include_history=False):
    """Ordered operations (move src -> dst, or modify a path) and what a preview reports beside them.

    ``blockers`` holds every independent reason not to apply, as path, problem and fix.

    ``keep_legacy_ids`` is the default now; 0.1.1 still sends it when it hands a plan to a newer version.
    """
    if convert_ids and keep_legacy_ids:
        raise MigrateError("--convert-ids conflicts with --keep-legacy-ids")
    from agtoosa.workflow import case_repair, hook_repair
    blockers: List[Dict[str, str]] = []

    def block(path, problem, fix):
        item = {"path": str(path), "problem": str(problem), "fix": fix}
        if item not in blockers:
            blockers.append(item)

    def safe(path: Path) -> bool:
        try:
            _assert_inside(root, path)
            return True
        except MigrateError as exc:
            block(path.relative_to(root).as_posix(), exc, UNSAFE_FIX)
            return False

    try:
        found = detect(root)
    except MigrateError as exc:
        block("", exc, UNSAFE_FIX)
        found = {"legacy_docs": None, "legacy_commands": [], "is_legacy": False}
    pairs, changes, problems = [], {}, []
    if not skip_case_fix:
        try:
            pairs, changes = case_repair.plan(root, problems)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            problems.append(("", f"cannot normalize docs: {exc}"))
    for path, text in problems:
        block(path, text, "fix it there, or use --skip-case-fix")
    removed, kept, settings = ([], [], None) if keep_legacy_hooks else hook_repair.inspect(root)
    codex_removed, codex_settings = [], None
    if not keep_legacy_hooks:  # DEV-408 AC-8: Codex hooks are repaired like Claude's
        codex_removed, codex_kept, codex_settings = hook_repair.inspect_codex(root)
        for note in codex_kept:
            if "malformed or unreadable" in note:
                block(hook_repair.CODEX, "malformed or unreadable", "fix it there, or use --keep-legacy-hooks")
            else:
                kept.append(note)
    if not found["is_legacy"] and not list_migrations(root) and not pairs and not settings and not codex_settings and not blockers and not (root / ".agtoosa").is_dir():
        raise MigrateError("no AgToosa-legacy files found (Docs/AgToosa_*, Docs/Master-Plan.md, platform agtoosa-* commands)")
    ops: List[Dict[str, str]] = []
    taken = set()
    before_rename = [(new, old) for old, new in reversed(pairs)]

    def dest(path: str) -> str:
        now = case_repair.translate(path, before_rename)  # a case-sensitive system still has the old folder name
        if safe(root / path) and (path.casefold() in taken or (root / path).exists() or (root / now).exists()):
            block(path, "destination collision: something is already there", "move or rename one of the two files")
        taken.add(path.casefold())
        return path

    if found["legacy_docs"]:
        docs = root / found["legacy_docs"]
        for src in sorted(p for p in docs.rglob("*") if p.is_file()):
            if not safe(src):
                continue
            rel = src.relative_to(root)
            part = src.relative_to(docs).parts[0].lower()
            if (pairs or skip_case_fix) and part in {"master-plan.md", "context"}:
                continue
            if src.relative_to(docs).parts[0].lower() in {"legacy", "specs", "tools", "archive"}:
                continue
            target = _docs_target(src.relative_to(docs), root, src, dest)
            if target is None or target == rel.as_posix() or _same_file(src, root / target):
                continue
            if target == "docs/Master-Plan.md":
                taken.add(target)
            ops.append({"op": "move", "src": rel.as_posix(), "dst": target})
    for cmd in found["legacy_commands"]:
        cmd_path = Path(cmd)
        if not safe(root / cmd_path):
            continue
        platform_root = next(r for r in LEGACY_PLATFORM_ROOTS if cmd_path.as_posix().startswith(r + "/"))
        sub = cmd_path.relative_to(platform_root)
        ops.append({"op": "move", "src": cmd, "dst": dest(f"{platform_root}/legacy-agtoosa/{sub.as_posix()}")})
    for pid in CONTEXT_PLATFORMS if ops else ():
        f = adapters.PLATFORMS[pid]["file"]
        if not any(o["op"] == "modify" and o["dst"] == f for o in ops):
            ops.append({"op": "modify" if (root / f).exists() else "create", "src": "", "dst": f, "platform": pid})
    left = []
    if found["legacy_docs"] and convert_ids:
        from agtoosa.workflow.criteria_conversion import ConversionError, edits
        try:
            converted, left = edits(root, docs, _assert_inside, changes)
            changes.update(converted)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            for path, text in exc.problems if isinstance(exc, ConversionError) else [("", exc)]:
                block(path, text, "fix it there, or leave out --convert-ids")
    if settings:
        changes[root / ".claude/settings.json"] = settings
    if codex_settings:
        changes[root / hook_repair.CODEX] = codex_settings
    if changes:
        for path, content in changes.items():
            rel = path.relative_to(root).as_posix()
            op = next((o for o in ops if o.get("src") == rel), None)
            if not op:
                op = {"op": "modify" if path.exists() else "create", "dst": rel, "src": ""}
                ops.append(op)
            op["content"] = content
            op["result"] = hashlib.sha256(content.encode()).hexdigest()
            if rel == ".claude/settings.json":
                op["actions"] = removed
            if rel == hook_repair.CODEX:
                op["actions"] = codex_removed
            if rel.startswith(".agtoosa/criterion-aliases/"):
                op["mapping"] = json.loads(content)["ids"]
    for op in ops:
        for key in ("src", "dst"):
            if op.get(key):
                original = op[key]
                op[key] = case_repair.translate(original, pairs)
                if original != op[key] and (key == "src" or not op.get("src")):
                    op["original"] = original
    ops = [{"op": "case", "src": old, "dst": new} for old, new in pairs] + ops
    try:
        _check(root, ops)
    except (MigrateError, OSError, subprocess.SubprocessError) as exc:
        fix = UNSAFE_FIX if "path" in str(exc) else "check that Git and the file can be read"
        block("", exc, "commit or stash your edits, then run it again" if "staged" in str(exc) else fix)
    retired = {op.get("original") or op["src"] for op in ops if op["op"] == "move" and {"legacy", "legacy-agtoosa"} & set(Path(op["dst"]).parts)}
    references, skipped = [], 0
    try:
        references, skipped = case_repair.references(root, pairs, changes, retired)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        block("", f"cannot look for old paths: {exc}", "check the files Git tracks, or use --skip-case-fix")
    if rewrite_refs and references:  # DEV-408 AC-5: code and config only; backed up and undone like every other edit
        for path, content in case_repair.rewrite(root, references, changes).items():
            rel = path.relative_to(root).as_posix()
            final = case_repair.translate(rel, pairs)
            op = next((o for o in ops if o["dst"] == final and o["op"] in ("modify", "create")), None)
            if op is None:
                op = {"op": "modify", "src": "", "dst": final}
                if final != rel:
                    op["original"] = rel
                ops.append(op)
            op["content"] = content
            op["result"] = hashlib.sha256(content.encode()).hexdigest()
            op["rewrites"] = sum(1 for r in references if r["path"] == rel and r["kind"] == case_repair.CODE)
        for ref in references:
            if ref["kind"] == case_repair.CODE:
                ref["rewritten"] = True
        try:
            _check(root, ops)
        except (MigrateError, OSError, subprocess.SubprocessError) as exc:
            block("", exc, "commit or stash your edits, then run it again")
    return ops, {"kept": kept, "old_ids": left, "blockers": blockers, "references": references, "skipped_files": skipped,
                 "include_history": include_history}


def blocked(blockers) -> str:
    return "\n".join(["migration blocked; no project file was changed:"] + [
        f"  {item['path'] + ': ' if item['path'] else ''}{item['problem']} ({item['fix']})" for item in blockers])


def _grouped(refs, verbose):
    if verbose:
        return [f"{r['path']}:{r['line']} {r['old']}" + (f" -> {r['new']}" if r.get("rewritten") or r.get("moved") else "")
                for r in refs]
    counts: Dict[str, int] = {}
    for r in refs:
        counts[r["path"]] = counts.get(r["path"], 0) + 1
    return [f"{path} — {n} ref{'s' if n > 1 else ''}" for path, n in counts.items()]


CASE_NOTE = "Case renames run as two Git moves through a temporary name, so case-insensitive disks (macOS, Windows) record them."


def step_line(op: Dict[str, Any]) -> str:
    """One readable line per step: ``move A -> B`` or ``modify FILE (what changes)`` (DEV-408 AC-1)."""
    if op["op"] in ("case", "move"):
        return f"{'rename' if op['op'] == 'case' else 'move'} {op['src']} -> {op['dst']}"
    detail = []
    if op.get("actions"):
        n = len(op["actions"])
        detail.append(f"removes {n} old hook{'s' if n != 1 else ''}")
    if op.get("mapping"):
        detail.append(f"{len(op['mapping'])} criterion IDs")
    if op.get("rewrites"):
        detail.append(f"{op['rewrites']} path{'s' if op['rewrites'] != 1 else ''}")
    if op.get("platform") and not op.get("result"):
        detail.append("adds the AgToosa rules block")
    elif op.get("result") and not detail:
        detail.append("fixes links")
    return f"{op['op']} {op['dst']}" + (f" ({', '.join(detail)})" if detail else "")


def apply_command(found: Dict[str, Any], options: Dict[str, Any]) -> str:
    """The exact command that applies this preview (DEV-408 AC-9)."""
    flags = [f"--{k.replace('_', '-')}" for k, on in options.items() if on and k != "verbose"]
    if not options.get("rewrite_refs") and any(r.get("kind") == "code" for r in found.get("references", [])):
        flags.append("--rewrite-refs")
    return " ".join(["agtoosa migrate legacy --apply", *flags])


def summary(found: Dict[str, Any], steps: int) -> str:
    """One line with the size of the plan and what is left (DEV-408 AC-9)."""
    refs = found.get("references", [])
    count = lambda kind, **extra: sum(1 for r in refs if r.get("kind") == kind and all(r.get(k) == v for k, v in extra.items()))
    parts = [f"{steps} step{'s' if steps != 1 else ''}"]
    rewritten = sum(1 for r in refs if r.get("rewritten"))
    if rewritten:
        parts.append(f"{rewritten} code refs rewritten")
    parts += [f"{count('code', rewritten=None)} code refs to change", f"{count('document')} in documents",
              f"{count('broken')} already broken", f"{count('history')} history " + ("listed" if found.get("include_history") else "skipped")]
    return "Summary: " + ", ".join(parts)


def notes(found: Dict[str, Any], limit: Optional[int] = None, verbose: bool = False) -> str:
    """What a migration leaves alone, for a preview or a result. ``limit`` shortens each list (DEV-408 AC-9)."""
    old = [f"{ref['path']}:{ref['line']} {ref['id']}" for ref in found["old_ids"]]
    refs = found["references"]
    kind = lambda name: [r for r in refs if r.get("kind", "document" if r["path"].lower().endswith(".md") else "code") == name]
    code = [r for r in kind("code") if not r.get("rewritten")]
    rewritten = [r for r in kind("code") if r.get("rewritten")]
    history = kind("history")
    sections = [("Kept as they are:", found["kept"]), ("Old IDs left in source files (not edited):", old),
                ("Code and config that still use the old folder name; change these in the same commit, or add --rewrite-refs:",
                 _grouped(code, verbose)),
                ("Rewritten by --rewrite-refs:", _grouped(rewritten, verbose)),
                ("Documents that still mention the old folder name; change the ones that matter:", _grouped(kind("document"), verbose)),
                ("Already broken before this migration; fix by hand:",
                 [f"{r['path']}:{r['line']} {r['old']}" for r in kind("broken")]),
                ("Fallbacks kept (they name the old and the new spelling on purpose):",
                 [f"{r['path']}:{r['line']} {r['old']}" for r in kind("fallback")])]
    if history and found.get("include_history"):
        sections.append(("History, left as it is:", _grouped(history, verbose)))
    if (code or kind("document")) and found["skipped_files"]:
        sections.append(("Not checked:", [f"{found['skipped_files']} binary or large file(s)"]))
    out = ""
    for title, lines in sections:
        shown = lines[:limit]
        if len(shown) < len(lines):
            shown = shown + [f"and {len(lines) - len(shown)} more; see agtoosa migrate legacy"]
        out += f"\n{title}" + "".join(f"\n  {line}" for line in shown) if lines else ""
    if history and not found.get("include_history"):
        files = len({r["path"] for r in history})
        out += f"\nHistory left out: {len(history)} refs in {files} file(s) (reports, archives, old changelog entries); show them with --include-history"
    return out


def _ready(root, options):
    """The plan, or every blocker as one error."""
    ops, found = _build(root, **options)
    if found["blockers"]:
        raise MigrateError(blocked(found["blockers"]))
    return ops, found


def _public(ops):
    return [{k: v for k, v in op.items() if k != "content"} for op in ops]


def plan(root: Path, **options):
    return _public(_ready(root, options)[0])


def report(root: Path, **options) -> Dict[str, Any]:
    """Everything a preview shows, including what blocks it. Read-only."""
    ops, found = _build(root, **options)
    return {"operations": _public(ops), **found}


def _snapshot(root: Path) -> Dict[str, str]:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(root).parts and MIGRATIONS.parts[0:2] != p.relative_to(root).parts[0:2]:
            out[p.relative_to(root).as_posix()] = _sha(p)
    return out


def _git(root, *args):
    run = subprocess.run(["git", "--literal-pathspecs", "-C", str(root), *args],
                         env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}, capture_output=True, timeout=30)
    if run.returncode:
        raise MigrateError(f"Git {args[0]} failed; check the index and working tree")
    return run.stdout.decode("utf-8")


def _index(root, paths, clean=False):
    if not (root / ".git").exists() or not paths:
        return ""
    dirty = _git(root, "status", "--porcelain", "--untracked-files=no", "--", *paths) if clean else ""
    if dirty:
        raise MigrateError("conflicting staged or unstaged edits in " + ", ".join(line[3:] for line in dirty.splitlines()))
    return _git(root, "ls-files", "--stage", "-z", "--", *paths)


def _paths(ops):
    return sorted({op[k] for op in ops for k in ("src", "dst") if op.get(k)})


def _check(root, ops):
    for rel in _paths(ops):
        _assert_inside(root, root / rel)
    _assert_inside(root, root / MIGRATIONS)
    for op in ops:
        path = root / (op.get("original") or op.get("src") or op["dst"])
        if path.is_file():
            op["before"] = _sha(path)
    return _index(root, _paths(ops), clean=True) if ops else ""


def _undo(root, ops, backup, dirs):
    for op in reversed(ops):
        src = op.get("src") or op["dst"]
        dst = root / op["dst"]
        if op["op"] == "case":
            from agtoosa.workflow.case_repair import rename
            rename(root, op["dst"], src)
            continue
        if op["op"] in ("move", "create"):
            dst.unlink(missing_ok=True)
        if op["op"] != "create":
            (root / src).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup / src, root / src)
    for d in sorted(dirs, key=lambda x: -x.count("/")):
        try:
            (root / d).rmdir()
        except OSError:
            pass


def apply(root: Path, *, expected=None, **options) -> Dict[str, Any]:
    ops, found = _ready(root, options)
    index = _check(root, ops)
    if expected is not None and expected != _public(ops):
        raise MigrateError("migration plan changed; preview again")
    if not ops:
        return {"id": None, "operations": 0, "moved": 0, "data_lost": [], "backup": None, **found}
    mid = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    tx = root / MIGRATIONS / mid
    backup = tx / "backup"
    tx.mkdir(mode=0o700, parents=True)
    completed, dirs = [], set()
    manifest = {"id": mid, "ops": completed, "created_dirs": [], "index_before": index, "data_lost": []}

    def persist():
        manifest["created_dirs"] = sorted(dirs)
        temp = tx / "manifest.tmp"
        temp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        temp.replace(tx / "manifest.json")

    try:
        persist()
        for op in ops:
            rec = {k: v for k, v in op.items() if k != "content"}
            rel = op.get("src") or op["dst"]
            src, dst = root / rel, root / op["dst"]
            for path in (src, dst):
                _assert_inside(root, path)
            if op["op"] == "case":
                from agtoosa.workflow.case_repair import rename
                rename(root, rel, op["dst"])
                completed.append(rec)
                persist()
                continue
            if op["op"] in ("move", "create") and dst.exists():
                raise MigrateError(f"destination collision: {dst}")
            if op["op"] != "create":
                if _sha(src) != op.get("before"):
                    raise MigrateError(f"changed input: {rel}")
                target = backup / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
            for directory in reversed(dst.parents):
                if not directory.exists():
                    directory.mkdir()
                    dirs.add(directory.relative_to(root).as_posix())
            completed.append(rec)
            persist()
            if op["op"] == "move":
                src.rename(dst)
            if "content" in op:
                dst.write_bytes(op["content"].encode("utf-8"))
            elif op["op"] != "move":
                adapters.install(root, [op["platform"]], journal=False)
            rec["sha_after"] = _sha(dst)
            rec["mode_after"] = dst.stat().st_mode
            persist()
        manifest["index_after"] = _index(root, _paths(ops))
        persist()
    except Exception as exc:
        try:
            _undo(root, completed, backup, dirs)
        except Exception as recovery:
            raise MigrateError(f"incomplete recovery; retain {tx}: {recovery}") from exc
        shutil.rmtree(tx)
        raise MigrateError(f"migration rolled back: {exc}") from exc
    return {"id": mid, "operations": len(ops), "moved": sum(o["op"] == "move" for o in ops),
            "data_lost": [], "backup": backup.relative_to(root).as_posix(), **found}


def _manifest(root: Path, mid: str) -> Dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", mid):
        raise MigrateError("invalid migration ID")
    path = root / MIGRATIONS / mid / "manifest.json"
    _assert_inside(root, path)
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
    for name in _paths(m["ops"]) + m["created_dirs"]:
        _assert_inside(root, root / name)
    if "index_after" in m and _index(root, _paths(m["ops"])) != m["index_after"]:
        raise MigrateError("Git index changed since migration")
    for op in m["ops"]:
        if op["op"] == "case":
            continue
        cur = root / op["dst"]
        if op["op"] != "create":
            source = backup / (op.get("src") or op["dst"])
            _assert_inside(backup, source)
            if not source.is_file() or op.get("before", _sha(source)) != _sha(source):
                raise MigrateError("missing or altered backup")
        if (not cur.is_file() or _sha(cur) != (op.get("sha_after") or op.get("sha"))
                or cur.stat().st_mode != op.get("mode_after", cur.stat().st_mode)
                or (op["op"] == "move" and (root / op["src"]).exists())):
            changed.append(op["dst"])
    if changed and not force:
        raise MigrateError("files changed since the migration: " + ", ".join(changed))
    _undo(root, m["ops"], backup, m["created_dirs"])
    shutil.rmtree(root / MIGRATIONS / mid)
    for leftover in (root / MIGRATIONS, root / ".agtoosa"):
        try:
            leftover.rmdir()  # only if we created it and it is empty again
        except OSError:
            pass
    return {"id": mid, "restored": len(m["ops"])}
