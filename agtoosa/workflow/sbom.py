"""CycloneDX software bill of materials from manifests and lockfiles (DEV-247).

Components come from requirements*.txt, pyproject.toml, package.json, package-lock.json, poetry.lock, uv.lock, Cargo.toml,
Cargo.lock and go.mod. A lockfile's resolved versions win over a manifest's ranges. The output is deterministic (the
serial number is derived from the content), so the same inputs give the same SBOM.

``validate`` checks the CycloneDX 1.5 required structure. It is not the full JSON schema, which is not bundled because the
project has no dependencies; run a schema validator in CI for the complete check.
"""

import hashlib
import json
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

from agtoosa.workflow import deps as dp

try:
    import tomllib
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore

PURL_TYPE = {"pypi": "pypi", "npm": "npm", "go": "golang", "cargo": "cargo"}
PURL = re.compile(r"^pkg:[a-z]+/[^@\s]+(@[^\s]+)?$")


def _lock_components(root: Path) -> Dict[Tuple[str, str], str]:
    found: Dict[Tuple[str, str], str] = {}
    pl = root / "package-lock.json"
    if pl.is_file():
        try:
            data = json.loads(pl.read_text(encoding="utf-8"))
            for key, info in (data.get("packages") or {}).items():
                name = key.split("node_modules/")[-1] if key else ""
                if name and isinstance(info, dict) and info.get("version"):
                    found[("npm", name)] = info["version"]
        except ValueError:
            pass
    for fname, eco in (("poetry.lock", "pypi"), ("uv.lock", "pypi"), ("Cargo.lock", "cargo")):
        path = root / fname
        if path.is_file() and tomllib:
            try:
                for pkg in tomllib.loads(path.read_text(encoding="utf-8")).get("package", []):
                    src = pkg.get("source") or {}
                    if pkg.get("name") and pkg.get("version") and not (isinstance(src, dict) and (src.get("virtual") or src.get("editable"))):
                        found[(eco, pkg["name"].lower() if eco == "pypi" else pkg["name"])] = pkg["version"]
            except tomllib.TOMLDecodeError:
                pass
    return found


def build(root: Path, name: str = "", version: str = "") -> Dict[str, Any]:
    manifest, bad = dp.parse_manifests(root)
    locked = _lock_components(root)
    comps: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for d in manifest:
        key = (d["eco"] or "", d["name"] or "")
        comps[key] = {"version": d["version"], "source": d["source"], "pinned": bool(d["version"])}
    for key, ver in locked.items():
        entry = comps.setdefault(key, {"source": "lockfile"})
        entry.update({"version": ver, "pinned": True})
    components = []
    for (eco, cname), info in sorted(comps.items()):
        ptype = PURL_TYPE.get(eco, eco)
        ver = info.get("version")
        purl = f"pkg:{ptype}/{cname}" + (f"@{ver}" if ver else "")
        comp: Dict[str, Any] = {"type": "library", "bom-ref": purl, "name": cname, "purl": purl}
        if ver:
            comp["version"] = ver
        else:
            comp["properties"] = [{"name": "agtoosa:unresolved", "value": "no exact version in manifest or lockfile"}]
        components.append(comp)
    digest = hashlib.sha256(json.dumps(components, sort_keys=True).encode()).hexdigest()
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "serialNumber": f"urn:uuid:{uuid.UUID(digest[:32])}", "version": 1,
        "metadata": {"component": {"type": "application", "name": name or root.resolve().name, "bom-ref": "root",
                                   **({"version": version} if version else {})},
                     "properties": [{"name": "agtoosa:unparsed-manifests", "value": ", ".join(bad)}] if bad else []},
        "components": components,
    }


def validate(doc: Dict[str, Any]) -> List[str]:
    errs: List[str] = []
    if doc.get("bomFormat") != "CycloneDX":
        errs.append("bomFormat must be CycloneDX")
    if not re.match(r"^1\.\d$", str(doc.get("specVersion", ""))):
        errs.append("specVersion must look like 1.5")
    if not re.match(r"^urn:uuid:[0-9a-f-]{36}$", str(doc.get("serialNumber", ""))):
        errs.append("serialNumber must be urn:uuid:<uuid>")
    if not isinstance(doc.get("version"), int) or doc["version"] < 1:
        errs.append("version must be a positive integer")
    refs = set()
    for i, c in enumerate(doc.get("components", [])):
        if c.get("type") not in ("library", "application", "framework", "container", "file", "device", "firmware", "data"):
            errs.append(f"components[{i}].type is invalid")
        if not c.get("name"):
            errs.append(f"components[{i}].name is required")
        if c.get("purl") and not PURL.match(c["purl"]):
            errs.append(f"components[{i}].purl is malformed")
        ref = c.get("bom-ref")
        if ref in refs:
            errs.append(f"components[{i}].bom-ref {ref} is duplicated")
        refs.add(ref)
    return errs
