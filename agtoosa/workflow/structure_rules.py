"""Configurable code-structure guardrails with enforcement levels (DEV-207).

Rules live in ``.agtoosa/structure.yml``. Each rule has a level: ``off``, ``warn`` or ``error``.
Python is checked with ``ast``; other files get file-length rules only (named as such in the receipt).
A file that cannot be parsed is reported as unexamined, never as passing.
"""

import ast
import fnmatch
from pathlib import Path
from typing import Any, Dict, List, Tuple

from agtoosa.core.findings import Finding
from agtoosa.security import policy as pol

CONFIG = Path(".agtoosa") / "structure.yml"
LEVELS = {"off": None, "warn": "warning", "error": "error"}
RULES: Dict[str, Tuple[str, str]] = {  # key -> (rule id, description)
    "max_file_lines": ("AGT-STRUCT-FILE", "File is longer than the configured limit"),
    "max_function_lines": ("AGT-STRUCT-FUNC", "Function is longer than the configured limit"),
    "max_params": ("AGT-STRUCT-PARAMS", "Function takes more parameters than the configured limit"),
    "max_nesting": ("AGT-STRUCT-NEST", "Function nests control flow deeper than the configured limit"),
    "forbidden_imports": ("AGT-STRUCT-IMPORT", "Module imports something the project forbids"),
}
RULE_IDS = {rid: desc for rid, desc in RULES.values()}
CODE_SUFFIXES = {".py": "python", ".js": "other", ".ts": "other", ".go": "other", ".java": "other", ".rs": "other", ".c": "other",
                 ".cpp": "other", ".rb": "other"}
SKIP_DIRS = {".git", ".agtoosa", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}


class StructureError(ValueError):
    pass


DEFAULT_TEXT = """version: 1
rules:
  max_file_lines:
    level: warn
    limit: 800
  max_function_lines:
    level: warn
    limit: 100
  max_params:
    level: warn
    limit: 7
  max_nesting:
    level: off
    limit: 5
  forbidden_imports:
    level: off
    modules: []
exclude:
  - tests/**
"""


def load(root: Path) -> Dict[str, Any]:
    path = root / CONFIG
    if not path.is_file():
        return {"rules": {}, "exclude": [], "configured": False}
    try:
        data = pol.parse_yaml(path.read_text(encoding="utf-8"))
    except pol.PolicyError as exc:
        raise StructureError(f"{CONFIG}: {exc}") from exc
    rules = data.get("rules") or {}
    for key, cfg in rules.items():
        if key not in RULES:
            raise StructureError(f"unknown rule '{key}'; expected one of {', '.join(RULES)}")
        if not isinstance(cfg, dict) or str(cfg.get("level", "off")) not in LEVELS:
            raise StructureError(f"rule '{key}' needs level: off, warn or error")
        if key != "forbidden_imports" and not isinstance(cfg.get("limit"), int):
            raise StructureError(f"rule '{key}' needs an integer limit")
    return {"rules": rules, "exclude": list(data.get("exclude") or []), "configured": True}


def _depth(node: ast.AST, cur: int = 0) -> int:
    nest = (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.AsyncFor, ast.AsyncWith)
    best = cur
    for child in ast.iter_child_nodes(node):
        best = max(best, _depth(child, cur + 1 if isinstance(child, nest) else cur))
    return best


def _level(cfg: Dict[str, Any], key: str):
    rule = cfg["rules"].get(key)
    return LEVELS[str(rule.get("level", "off"))] if rule else None


def check_file(rel: str, text: str, cfg: Dict[str, Any]) -> Tuple[List[Finding], bool]:
    """Findings for one file, and whether it was fully examined."""
    out: List[Finding] = []
    rules = cfg["rules"]

    def add(key: str, msg: str, line: int = 0) -> None:
        level = _level(cfg, key)
        if level:
            out.append(Finding(RULES[key][0], level, msg, rel, line or None, f"Adjust `{key}` in {CONFIG} or refactor"))

    n_lines = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
    if "max_file_lines" in rules and n_lines > rules["max_file_lines"]["limit"]:
        add("max_file_lines", f"{rel} has {n_lines} lines (limit {rules['max_file_lines']['limit']})")
    if not rel.endswith(".py"):
        return out, True
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return out, False
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            length = (node.end_lineno or node.lineno) - node.lineno + 1
            if "max_function_lines" in rules and length > rules["max_function_lines"]["limit"]:
                add("max_function_lines", f"{node.name} is {length} lines (limit {rules['max_function_lines']['limit']})", node.lineno)
            a = node.args
            count = len(a.posonlyargs) + len(a.args) + len(a.kwonlyargs) - (1 if a.args and a.args[0].arg in ("self", "cls") else 0)
            if "max_params" in rules and count > rules["max_params"]["limit"]:
                add("max_params", f"{node.name} takes {count} parameters (limit {rules['max_params']['limit']})", node.lineno)
            if "max_nesting" in rules:
                depth = _depth(node)
                if depth > rules["max_nesting"]["limit"]:
                    add("max_nesting", f"{node.name} nests {depth} deep (limit {rules['max_nesting']['limit']})", node.lineno)
        elif "forbidden_imports" in rules and isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [x.name for x in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            banned = [str(m) for m in rules["forbidden_imports"].get("modules") or []]
            for name in names:
                if any(name == b or name.startswith(b + ".") for b in banned):
                    add("forbidden_imports", f"imports forbidden module {name}", node.lineno)
    return out, True


def run(root: Path) -> Dict[str, Any]:
    cfg = load(root)
    findings: List[Finding] = []
    unexamined: List[str] = []
    examined = 0
    if cfg["configured"]:
        for path in sorted(root.rglob("*")):
            rel = path.relative_to(root).as_posix()
            if (not path.is_file() or path.suffix not in CODE_SUFFIXES or set(path.relative_to(root).parts[:-1]) & SKIP_DIRS
                    or any(fnmatch.fnmatch(rel, pat) for pat in cfg["exclude"])):
                continue
            try:
                found, ok = check_file(rel, path.read_text(encoding="utf-8"), cfg)
            except (OSError, UnicodeDecodeError):
                unexamined.append(rel)
                continue
            findings += found
            if ok:
                examined += 1
            else:
                unexamined.append(rel)
    return {"configured": cfg["configured"], "findings": findings, "examined": examined, "unexamined": unexamined}
