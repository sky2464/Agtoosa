"""Registry, catalog and verified install of packs (DEV-234). Offline by default."""

import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from agtoosa.core import safe_write
from agtoosa.security import policy as pol
from agtoosa.workflow import official_packs

PACKS = Path(".agtoosa") / "packs"
INSTALLED = PACKS / "installed.json"
MAX_PACK_BYTES = 256 * 1024
VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
RANGE = re.compile(rf"(>=|<=|>|<|==){VERSION.pattern}( (>=|<=|>|<|==){VERSION.pattern})*")
SUFFIXES = (".md", ".json")
MANIFEST_FIELDS = {"schema_version": str, "name": str, "version": str, "kind": str, "summary": str, "tags": list, "compatibility": dict, "maintenance": dict, "files": list}
REQUIRED_FILES = {"extension": ("manifest.json", "SKILL.md", "EXAMPLES.md", "COMPATIBILITY.md", "MAINTENANCE.md"), "preset": ("README.md",)}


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
    if not official_packs.NAME.fullmatch(str(pack.get("name", ""))):
        errs.append("bad pack name")
    if pack.get("kind") not in ("extension", "preset"):
        errs.append("kind must be extension or preset")
    for rel, text in sorted(pack.get("files", {}).items()):
        if official_packs.escapes(rel):
            errs.append(f"{rel}: path escapes the pack")
        elif not isinstance(text, str) or not text.strip():
            errs.append(f"{rel}: empty")
        elif rel.endswith(".md") and not re.match(r"^---\nname: [\w-]+\ndescription: .+\n---\n", text):
            errs.append(f"{rel}: missing front matter with name and description")
    if pack.get("kind") == "preset" and not pack.get("includes"):
        errs.append("a preset must list includes")
    return errs


def preview(root: Path, name: str, index: Optional[Dict[str, Any]] = None, pack: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    index = index or official_index()
    entry = index["packs"].get(name)
    if entry is None:
        raise RegistryError(f"no pack '{name}' in the registry")
    pack = pack if pack is not None else official_packs.PACKS.get(name)
    if pack is None:
        raise RegistryError(f"'{name}' is listed but its content was not provided")
    if pack.get("name") != name:
        raise RegistryError(f"the content provided for '{name}' names another pack")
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


def _manifest_problems(doc: Dict[str, Any], folder_name: str) -> List[str]:
    errs = [f"manifest.json: '{key}' is missing or not a {kind.__name__}" for key, kind in MANIFEST_FIELDS.items() if not isinstance(doc.get(key), kind)]
    if errs:
        return errs
    if doc["schema_version"] != "1.0":
        errs.append("manifest.json: schema_version must be 1.0")
    if doc["name"] != folder_name:
        errs.append(f"manifest.json: name '{doc['name']}' does not match the folder '{folder_name}'")
    if not VERSION.fullmatch(doc["version"]):
        errs.append(f"manifest.json: version '{doc['version']}' is not MAJOR.MINOR.PATCH")
    if not doc["summary"].strip():
        errs.append("manifest.json: summary is empty")
    if not RANGE.fullmatch(str(doc["compatibility"].get("agtoosa", ""))):
        errs.append("manifest.json: compatibility.agtoosa must be a version range such as '>=0.0.7'")
    errs += [f"manifest.json: maintenance.{key} is missing" for key in ("owner", "support", "lifecycle", "reviewed_at") if not doc["maintenance"].get(key)]
    return errs


def _listed_problems(folder: Path, doc: Dict[str, Any]) -> List[str]:
    """Compare the manifest's file list with the folder, and check the content of each listed file."""
    errs, texts = [], {}
    listed = [str(rel) for rel in doc["files"]]
    errs += [f"{rel}: listed more than once" for rel in sorted({r for r in listed if listed.count(r) > 1})]
    errs += [f"{rel}: every {doc['kind']} must list it" for rel in REQUIRED_FILES.get(doc["kind"], ()) if rel not in listed]
    for rel in dict.fromkeys(listed):
        try:
            texts[rel] = official_packs.pack_text(folder, rel)
        except official_packs.PackError as exc:
            errs.append(str(exc))
            continue
        if not rel.endswith(SUFFIXES):
            errs.append(f"{rel}: only {' and '.join(SUFFIXES)} files are allowed")
        if safe_write.has_secret(texts[rel]):
            errs.append(f"{rel}: looks like it contains a credential")
    present = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_symlink() or not p.is_dir()}
    errs += [f"{rel}: not listed in manifest.json" for rel in sorted(present - set(listed) - {official_packs.MANIFEST})]
    if sum(len(t.encode("utf-8")) for t in texts.values()) > MAX_PACK_BYTES:
        errs.append("the pack is too large")
    return errs + render_problems({**doc, "files": texts})


def _include_problems(doc: Dict[str, Any], extensions: Set[str]) -> List[str]:
    includes = doc.get("includes", [])
    if not isinstance(includes, list):
        return ["manifest.json: 'includes' is not a list"]
    if doc["kind"] != "preset":
        return ["manifest.json: only a preset can list includes"] if includes else []
    return [f"manifest.json: includes '{inc}', which is not a known extension" for inc in includes if not isinstance(inc, str) or inc not in extensions]


def _extensions(folders: List[Path]) -> Set[str]:
    names = set()
    for folder in folders:
        try:
            if official_packs.read_manifest(folder).get("kind") == "extension":
                names.add(folder.name)
        except official_packs.PackError:
            continue
    return names


def validate(folder: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Check pack folders against their manifests (DEV-333): the official packs, one pack, or a folder of packs."""
    official = official_packs.pack_folders()
    if folder is None:
        targets = official
    elif not folder.is_dir():
        raise RegistryError(f"{folder} is not a folder")
    else:
        folder = folder.resolve()
        targets = [folder] if (folder / official_packs.MANIFEST).exists() else official_packs.pack_folders(folder)
    if not targets:
        raise RegistryError(f"no packs found in {folder or official_packs.PACKS_DIR}")
    extensions = _extensions([*official, *targets])
    out = []
    for target in targets:
        row: Dict[str, Any] = {"name": target.name, "version": "", "kind": "", "files": 0, "problems": []}
        try:
            doc = official_packs.read_manifest(target)
        except official_packs.PackError as exc:
            row["problems"] = [str(exc)]
        else:
            row["problems"] = _manifest_problems(doc, target.name)
            if isinstance(doc.get("files"), list) and isinstance(doc.get("kind"), str):
                row["problems"] += _listed_problems(target, doc) + _include_problems(doc, extensions)
                row.update(version=str(doc.get("version", "")), kind=doc["kind"], files=len(doc["files"]))
        out.append(row)
    return out
