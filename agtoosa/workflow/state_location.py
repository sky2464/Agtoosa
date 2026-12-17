"""Out-of-repo mode: keep .agtoosa outside the code folder, behind a symlink (DEV-222)."""

import hashlib
import os
import shutil
from pathlib import Path
from typing import Any, Dict


class LocationError(ValueError):
    pass


def target_for(root: Path, base: Path) -> Path:
    return base / hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:12]


def status(root: Path) -> Dict[str, Any]:
    p = root / ".agtoosa"
    if p.is_symlink():
        return {"mode": "external", "target": os.readlink(p)}
    return {"mode": "in-repo" if p.is_dir() else "none", "target": None}


def externalize(root: Path, base: Path) -> Path:
    p = root / ".agtoosa"
    if p.is_symlink():
        raise LocationError("already external: " + os.readlink(p))
    base = base.resolve()
    if base == root.resolve() or root.resolve() in base.parents:
        raise LocationError("the target must be outside the repository")
    target = target_for(root, base)
    if target.exists() and any(target.iterdir()):
        raise LocationError(f"{target} already holds state; choose another folder")
    target.mkdir(parents=True, exist_ok=True)
    if p.is_dir():
        for child in p.iterdir():
            shutil.move(str(child), str(target / child.name))
        p.rmdir()
    try:
        p.symlink_to(target, target_is_directory=True)
    except OSError as exc:
        p.mkdir(exist_ok=True)
        for child in target.iterdir():
            shutil.move(str(child), str(p / child.name))
        raise LocationError(f"cannot create a symlink here ({exc}); out-of-repo mode needs symlink support") from exc
    return target


def internalize(root: Path) -> Path:
    p = root / ".agtoosa"
    if not p.is_symlink():
        raise LocationError("state is not external")
    target = Path(os.readlink(p))
    p.unlink()
    p.mkdir()
    for child in target.iterdir():
        shutil.copytree(child, p / child.name) if child.is_dir() else shutil.copy2(child, p / child.name)
    return p
