"""Registry, catalog and verified install of packs (DEV-234). Offline by default."""

import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agtoosa.core import safe_write
from agtoosa.security import policy as pol
from agtoosa.workflow import official_packs

PACKS = Path(".agtoosa") / "packs"
INSTALLED = PACKS / "installed.json"
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
NAME = re.compile(r"^[a-z][a-z0-9-]{1,40}$")
MAX_PACK_BYTES = 256 * 1024
MANIFEST_TEXT = ("name", "version", "kind", "summary")


class RegistryError(ValueError):
    pass


def digest(pack: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(pack, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def official_index() -> Dict[str, Any]:
    return {"packs": {n: {"version": p["version"], "kind": p["kind"], "sha256": digest(p), "summary": p["summary"]} for n, p in sorted(official_packs.PACKS.items())}}


def load_index(root: Path, index_url: Optional[str] = None, fetch: Optional[Callable[[str], bytes]] = None) -> Dict[str, Any]:
    """The built-in official index, or a remote one when a URL is given and the policy allows the network."""
    if not index_url:
        return official_index()
    if not index_url.startswith("https://"):
        raise RegistryError("only https registry URLs are accepted")
    policy = pol.load(root)
    if policy is not None and not pol.check(policy, "network", index_url.split("/")[2], root).allow:
        raise RegistryError("the policy does not allow this registry host")
    data = (fetch or _fetch)(index_url)
    try:
        doc = json.loads(data.decode("utf-8"))
        if not isinstance(doc.get("packs"), dict):
            raise ValueError
    except ValueError as exc:
        raise RegistryError("the registry index is not valid") from exc
    return doc


def _fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=10) as resp:  # noqa: S310 - https only, checked above
        return resp.read(MAX_PACK_BYTES * 4)


def installed(root: Path) -> Dict[str, Any]:
    path = root / INSTALLED
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        return {}


def render_problems(pack: Dict[str, Any]) -> List[str]:
    """Render test: every file is non-empty markdown with front matter naming the pack, and paths stay inside the pack."""
    errs: List[str] = []
    if not NAME.match(str(pack.get("name", ""))):
        errs.append("bad pack name")
    if pack.get("kind") not in ("extension", "preset"):
        errs.append("kind must be extension or preset")
    for rel, text in sorted(pack.get("files", {}).items()):
        if not official_packs.is_contained(PACKS, rel):
            errs.append(f"{rel}: path escapes the pack")
        elif not isinstance(text, str) or not text.strip():
            errs.append(f"{rel}: empty")
        elif rel.endswith(".md") and not re.match(r"^---\nname: [\w-]+\ndescription: .+\n---\n", text):
            errs.append(f"{rel}: missing front matter with name and description")
    if pack.get("kind") == "preset" and not pack.get("includes"):
        errs.append("a preset must list includes")
    return errs


def manifest_problems(folder: Path) -> List[str]:
    """What is wrong with one pack folder: its manifest, its file list, and the files themselves."""
    try:
        path = folder / "manifest.json"
        if path.stat().st_size > MAX_PACK_BYTES:
            return ["manifest.json: too large"]
        meta = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return ["manifest.json: missing or unreadable"]
    except ValueError:
        return ["manifest.json: not valid JSON"]
    if not isinstance(meta, dict):
        return ["manifest.json: must be a JSON object"]
    errs = [f"manifest.json: {key} must be non-empty text" for key in MANIFEST_TEXT if not isinstance(meta.get(key), str) or not meta[key].strip()]
    if type(meta.get("schema_version")) is not int or meta["schema_version"] != 1:
        errs.append("manifest.json: schema_version must be 1")
    if meta.get("name") != folder.name:
        errs.append(f"manifest.json: name must match the folder ({folder.name})")
    if not VERSION.match(str(meta.get("version", ""))):
        errs.append("manifest.json: version must look like 1.2.3")
    includes = meta.get("includes", [])
    if not isinstance(includes, list) or not all(isinstance(i, str) and NAME.match(i) for i in includes):
        errs.append("manifest.json: includes must be a list of pack names")
    listed = meta.get("files")
    if not isinstance(listed, list) or not listed or not all(isinstance(rel, str) for rel in listed):
        return errs + ["manifest.json: files must be a non-empty list of paths"]
    if len(set(listed)) != len(listed):
        errs.append("manifest.json: files lists a path twice")
    texts: Dict[str, Any] = {}
    size = 0
    for rel in sorted(set(listed)):
        if not official_packs.is_contained(folder, rel):
            errs.append(f"{rel}: path escapes the pack")
            continue
        target = folder / rel
        if not target.is_file():
            errs.append(f"{rel}: listed but missing")
            continue
        size += target.stat().st_size
        if size > MAX_PACK_BYTES:
            return errs + ["the pack is too large"]
        try:
            texts[rel] = target.read_text(encoding="utf-8")
        except (OSError, ValueError):
            errs.append(f"{rel}: not readable as UTF-8 text")
            continue
        if safe_write.has_secret(texts[rel]):
            errs.append(f"{rel}: looks like it contains a credential")
    present = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_symlink() or not p.is_dir()}
    errs += [f"{rel}: not listed in the manifest" for rel in sorted(present - set(listed))]
    return errs + render_problems({**meta, "files": texts})


def validate(base: Optional[Path] = None, name: Optional[str] = None) -> Dict[str, List[str]]:
    """Problems by pack for every folder under `base` (default: the packs that ship with Agtoosa), or for one pack."""
    base = base or official_packs.PACK_DIR
    folders = {p.name: p for p in sorted(base.iterdir()) if p.is_dir()} if base.is_dir() else {}
    if not folders:
        raise RegistryError(f"no packs found in {base}")
    if name is not None and name not in folders:
        raise RegistryError(f"no pack folder '{name}' to validate")
    known = set(folders) | set(official_packs.PACKS)
    out: Dict[str, List[str]] = {}
    for pack, folder in folders.items():
        if name is not None and pack != name:
            continue
        out[pack] = manifest_problems(folder)
        if not out[pack]:
            includes = json.loads((folder / "manifest.json").read_text(encoding="utf-8")).get("includes", [])
            out[pack] = [f"manifest.json: includes unknown pack {i}" for i in includes if i not in known]
    return out


def preview(root: Path, name: str, index: Optional[Dict[str, Any]] = None, pack: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    index = index or official_index()
    entry = index["packs"].get(name)
    if entry is None:
        raise RegistryError(f"no pack '{name}' in the registry")
    pack = pack if pack is not None else official_packs.PACKS.get(name)
    if pack is None:
        raise RegistryError(f"'{name}' is listed but its content was not provided")
    if digest(pack) != entry["sha256"]:
        raise RegistryError(f"checksum mismatch for {name}; refusing to install")
    if len(json.dumps(pack)) > MAX_PACK_BYTES:
        raise RegistryError("the pack is too large")
    problems = render_problems(pack)
    if problems:
        raise RegistryError(f"{name} does not render: " + "; ".join(problems[:3]))
    return {"name": name, "version": pack["version"], "kind": pack["kind"], "sha256": entry["sha256"],
            "writes": [f"{PACKS.as_posix()}/{name}/{rel}" for rel in sorted(pack["files"])], "includes": pack.get("includes", [])}


def install(root: Path, name: str, consent: bool, index: Optional[Dict[str, Any]] = None, pack: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    plan = preview(root, name, index, pack)
    if not consent:
        raise RegistryError("installing needs explicit consent: pass --yes after reading the preview")
    pack = pack if pack is not None else official_packs.PACKS[name]
    for rel, text in pack["files"].items():
        safe_write.write(root / PACKS / name / rel, text, root=root, label=f"pack {name}")
    for inc in pack.get("includes", []):
        if inc not in installed(root) and inc != name:
            install(root, inc, True, index)
    state = installed(root)
    state[name] = {"version": pack["version"], "sha256": plan["sha256"], "kind": pack["kind"]}
    path = root / INSTALLED
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return plan


def search(index: Dict[str, Any], term: str) -> List[str]:
    t = term.lower()
    return sorted(n for n, e in index["packs"].items() if t in n or t in e.get("summary", "").lower())
