"""Architecture-first scaffolding and pattern validation (DEV-210). Python import direction only."""

import ast
import json
import re
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.core import safe_write
from agtoosa.core.findings import Finding

CONFIG = Path(".agtoosa") / "pattern.json"
# layers from the innermost (may be imported by everyone) to the outermost (imports others, never imported by inner layers)
PATTERNS: Dict[str, Dict[str, Any]] = {
    "layered": {"layers": ["domain", "app", "infra"], "about": "domain holds the rules, app the use cases, infra the I/O. Imports point inward only."},
    "hexagonal": {"layers": ["domain", "ports", "adapters"], "about": "domain is pure, ports are the interfaces it needs, adapters implement them."},
    "cli": {"layers": ["core", "commands"], "about": "core is the logic, commands are thin entry points over it."},
}
NAME = re.compile(r"^[a-z][a-z0-9_]{1,30}$")


class ScaffoldError(ValueError):
    pass


def plan(pattern: str, name: str) -> Dict[str, str]:
    if pattern not in PATTERNS:
        raise ScaffoldError(f"pattern must be one of {', '.join(PATTERNS)}")
    if not NAME.match(name):
        raise ScaffoldError("name must be a lowercase python package name")
    layers = PATTERNS[pattern]["layers"]
    files = {f"src/{name}/__init__.py": ""}
    for i, layer in enumerate(layers):
        allowed = ", ".join(layers[:i + 1])
        files[f"src/{name}/{layer}/__init__.py"] = ""
        files[f"src/{name}/{layer}/README.md"] = f"# {layer}\n\nMay import from: {allowed}.\n"
    files["docs/architecture.md"] = (f"# Architecture: {pattern}\n\n{PATTERNS[pattern]['about']}\n\nLayers, innermost first: {' → '.join(layers)}.\n"
                                     "A layer may import itself and layers to its left, never to its right. `agtoosa scaffold validate` checks this.\n")
    files[CONFIG.as_posix()] = json.dumps({"pattern": pattern, "package": name, "layers": layers}, indent=1) + "\n"
    return files


def init(root: Path, pattern: str, name: str) -> List[str]:
    files = plan(pattern, name)
    clash = [f for f in files if (root / f).exists()]
    if clash:
        raise ScaffoldError("would overwrite: " + ", ".join(sorted(clash)[:3]))
    for rel, text in files.items():
        safe_write.write(root / rel, text, root=root, label="scaffold")
    return sorted(files)


def _imports(path: Path) -> List[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, OSError, UnicodeDecodeError):
        return []
    out: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            out.append(("." * node.level) + (node.module or ""))
            if node.module is None:
                out += [("." * node.level) + a.name for a in node.names]
    return out


def validate(root: Path) -> List[Finding]:
    cfg_path = root / CONFIG
    if not cfg_path.is_file():
        return [Finding("AGT-PATTERN-NONE", "error", "no pattern chosen", help="run `agtoosa scaffold init PATTERN NAME`")]
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    layers, pkg = cfg["layers"], cfg["package"]
    base = root / "src" / pkg
    out: List[Finding] = []
    for layer in layers:
        if not (base / layer).is_dir():
            out.append(Finding("AGT-PATTERN-MISSING", "error", f"layer '{layer}' is missing", f"src/{pkg}/{layer}"))
    for i, layer in enumerate(layers):
        for f in sorted((base / layer).rglob("*.py")) if (base / layer).is_dir() else []:
            rel = f.relative_to(root).as_posix()
            for imp in _imports(f):
                parts = [p for p in imp.lstrip(".").split(".") if p]
                hit = next((layers.index(p) for p in parts if p in layers), None)
                if hit is not None and hit > i:
                    out.append(Finding("AGT-PATTERN-IMPORT", "error", f"{layer} imports {layers[hit]} ({imp}); imports must point inward", rel,
                                       help=f"{layer} may import only {', '.join(layers[:i + 1])}"))
    return out
