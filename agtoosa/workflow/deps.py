"""Dependency freshness and vulnerability check across registries (DEV-206).

Reads pinned dependencies from requirements*.txt, pyproject.toml, package.json, go.mod and Cargo.toml.
Looks up PyPI/npm (freshness) and OSV (vulnerabilities). Results are cached in ``.agtoosa/deps-cache.json``.
A package that cannot be looked up (offline, host denied by policy, registry error) is reported as unexamined
with its reason; an unreachable registry is never reported as "no vulnerabilities".
"""

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from agtoosa.core.findings import Finding
from agtoosa.security import policy as pol

try:
    import tomllib
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore

CACHE = Path(".agtoosa") / "deps-cache.json"
OSV_ECOSYSTEM = {"pypi": "PyPI", "npm": "npm", "go": "Go", "cargo": "crates.io"}
HOSTS = {"pypi": "pypi.org", "npm": "registry.npmjs.org", "osv": "api.osv.dev"}
Fetcher = Callable[[str, str, Optional[str]], Dict[str, Any]]


class DepsError(ValueError):
    pass


def vkey(version: str) -> Tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", version.split("+")[0].split("-")[0])[:4]) or (0,)


def parse_manifests(root: Path) -> Tuple[List[Dict[str, Optional[str]]], List[str]]:
    """Dependencies as {eco, name, version|None, source}, plus manifests that could not be read."""
    deps: List[Dict[str, Optional[str]]] = []
    bad: List[str] = []

    def add(eco: str, name: str, spec: str, src: str) -> None:
        m = re.fullmatch(r"\s*(?:==|===)?\s*v?(\d[\w.\-+]*)\s*", spec or "")
        exact = bool(m) and (spec.strip().startswith(("==", "===")) or eco != "pypi")
        deps.append({"eco": eco, "name": name.lower() if eco == "pypi" else name, "version": m.group(1) if exact and m else None,
                     "source": src})

    for path in sorted(root.glob("requirements*.txt")):
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            m = re.match(r"^([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?\s*([<>=!~].*)?$", line)
            if m:
                add("pypi", m.group(1), (m.group(2) or "").split(";")[0].strip(), path.name)
    py = root / "pyproject.toml"
    if py.is_file() and tomllib:
        try:
            data = tomllib.loads(py.read_text(encoding="utf-8"))
            for item in (data.get("project") or {}).get("dependencies", []):
                m = re.match(r"^([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?\s*([<>=!~].*)?$", item.split(";")[0].strip())
                if m:
                    add("pypi", m.group(1), (m.group(2) or "").strip(), "pyproject.toml")
        except tomllib.TOMLDecodeError:
            bad.append("pyproject.toml")
    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            for section in ("dependencies", "devDependencies"):
                for name, spec in (data.get(section) or {}).items():
                    add("npm", name, str(spec), "package.json")
        except ValueError:
            bad.append("package.json")
    gomod = root / "go.mod"
    if gomod.is_file():
        for m in re.finditer(r"^\s*(?:require\s+)?([\w.\-/]+\.[\w.\-/]+)\s+v([\d.]+\S*)\s*$", gomod.read_text(encoding="utf-8"), re.M):
            add("go", m.group(1), m.group(2), "go.mod")
    cargo = root / "Cargo.toml"
    if cargo.is_file() and tomllib:
        try:
            data = tomllib.loads(cargo.read_text(encoding="utf-8"))
            for name, spec in (data.get("dependencies") or {}).items():
                add("cargo", name, spec if isinstance(spec, str) else str(spec.get("version", "")) if isinstance(spec, dict) else "",
                    "Cargo.toml")
        except tomllib.TOMLDecodeError:
            bad.append("Cargo.toml")
    return deps, bad


def _http(url: str, body: Optional[dict] = None) -> Any:
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "User-Agent": "agtoosa-deps"})
    with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310 (fixed https hosts only)
        return json.loads(resp.read().decode("utf-8"))


def live_fetch(eco: str, name: str, version: Optional[str]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"latest": None, "advisories": []}
    if eco == "pypi":
        out["latest"] = _http(f"https://pypi.org/pypi/{name}/json")["info"]["version"]
    elif eco == "npm":
        out["latest"] = _http(f"https://registry.npmjs.org/{name.replace('/', '%2F')}/latest")["version"]
    if version:
        res = _http("https://api.osv.dev/v1/query", {"version": version, "package": {"name": name, "ecosystem": OSV_ECOSYSTEM[eco]}})
        out["advisories"] = [{"id": v.get("id"), "summary": (v.get("summary") or "")[:120]} for v in res.get("vulns", [])]
    return out


def _load_cache(root: Path) -> Dict[str, Any]:
    try:
        return json.loads((root / CACHE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def check(root: Path, fetch: Optional[Fetcher] = None, offline: bool = False, max_major_behind: int = 1) -> Dict[str, Any]:
    deps, bad = parse_manifests(root)
    policy = pol.load(root)
    cache = _load_cache(root)
    fetch = fetch or live_fetch
    findings: List[Finding] = [Finding("AGT-DEPS-MANIFEST", "warning", f"could not parse {b}", b) for b in bad]
    unexamined: List[Dict[str, str]] = []
    checked = 0
    for d in deps:
        eco, name, ver, src = d["eco"] or "", d["name"] or "", d["version"], d["source"] or ""
        key = f"{eco}:{name}:{ver or ''}"
        info = cache.get(key)
        if info is None:
            hosts = [HOSTS.get(eco, ""), HOSTS["osv"]]
            denied = next((h for h in hosts if h and policy and not pol.check(policy, "network", f"https://{h}").allow), None)
            if offline:
                unexamined.append({"item": f"{name} ({eco})", "reason": "offline and not in cache"})
                continue
            if denied:
                unexamined.append({"item": f"{name} ({eco})", "reason": f"policy denies network host {denied}"})
                continue
            try:
                info = fetch(eco, name, ver)
            except (urllib.error.URLError, OSError, ValueError, KeyError) as exc:
                unexamined.append({"item": f"{name} ({eco})", "reason": f"registry lookup failed: {type(exc).__name__}"})
                continue
            cache[key] = info
        checked += 1
        if not ver:
            findings.append(Finding("AGT-DEPS-UNPINNED", "warning", f"{name} is not pinned to an exact version, so vulnerabilities "
                                    "cannot be matched", src, help=f"Pin {name} (for pip: {name}==<version>)"))
        else:
            for adv in info.get("advisories", []):
                findings.append(Finding("AGT-DEPS-VULN", "error", f"{name} {ver} has advisory {adv['id']}: {adv.get('summary', '')}",
                                        src, help=f"Upgrade {name} to a fixed version"))
            latest = info.get("latest")
            if latest and vkey(latest)[0] - vkey(ver)[0] >= max(1, max_major_behind):
                findings.append(Finding("AGT-DEPS-STALE", "warning", f"{name} {ver} is behind latest {latest}", src,
                                        help=f"Upgrade {name} to {latest}"))
    (root / CACHE).parent.mkdir(parents=True, exist_ok=True)
    if cache:
        (root / CACHE).write_text(json.dumps(cache, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"dependencies": len(deps), "checked": checked, "findings": findings, "unexamined": unexamined}
