"""The official packs. Plain markdown skills read from `packs/<name>/`; no code is installed."""

import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Dict

PACK_DIR = Path(__file__).resolve().parent / "packs"


def _skill(name: str, desc: str, rules: list) -> Dict[str, str]:
    body = "\n".join(f"- {r}" for r in rules)
    return {f"{name}/SKILL.md": f"---\nname: {name}\ndescription: {desc}\n---\n\n# {name}\n\n{body}\n"}


def _pack(name: str, summary: str, rules: list) -> Dict[str, Any]:
    return {"name": name, "version": "1.0.0", "kind": "extension", "summary": summary, "files": _skill(name, summary, rules)}


def is_contained(base: Path, rel: Any) -> bool:
    """True when `rel` is a plain relative path that stays inside `base`, also after links are followed."""
    if not isinstance(rel, str) or not rel or "\\" in rel or PureWindowsPath(rel).drive:
        return False
    parts = PurePosixPath(rel)
    return not parts.is_absolute() and ".." not in parts.parts and (base / rel).resolve().is_relative_to(base.resolve())


def load_packs(base: Path = PACK_DIR) -> Dict[str, Dict[str, Any]]:
    """Every pack folder under `base`, with the files its manifest lists.

    A folder that cannot be read is left out, so one bad pack does not stop the whole CLI from starting.
    """
    packs: Dict[str, Dict[str, Any]] = {}
    for path in sorted(base.glob("*/manifest.json")):
        name = path.parent.name
        try:
            meta = json.loads(path.read_text(encoding="utf-8"))
            if not all(is_contained(path.parent, rel) for rel in meta["files"]):
                continue
            files = {f"{name}/{rel}": (path.parent / rel).read_text(encoding="utf-8") for rel in meta["files"]}
            packs[name] = {"name": meta["name"], "version": meta["version"], "kind": meta["kind"], "summary": meta["summary"], "files": files}
            if meta.get("includes"):
                packs[name]["includes"] = list(meta["includes"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return packs


PACKS: Dict[str, Dict[str, Any]] = {
    **load_packs(),
    "web-stack": {"name": "web-stack", "version": "1.0.0", "kind": "preset", "summary": "Preset: web, api and security together",
                  "includes": ["web", "api", "security"], "files": {"web-stack/README.md": "---\nname: web-stack\ndescription: Preset of web, api and security packs\n---\n\nInstalls web, api and security in this order.\n"}},
}
