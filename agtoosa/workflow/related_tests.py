"""Choose the single tests a change can break, from the project graph (DEV-401).

Start at the functions whose code changed and follow the graph's callers up to test functions. Three links the
graph does not hold are added from the source text:

* a changed constant or class attribute reaches the functions that name it;
* a command handler reaches the tests that run that command through ``main([...])``;
* any other file reaches the tests that name it, and tests that scan this repository run when code changed.

A change to comments, or to files no test names, needs no test. Without a usable answer the result is ``None``
with the reason, and the caller decides what to run instead.
"""

from __future__ import annotations

import ast
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Set, Tuple

from agtoosa.graph.store import GraphStore

CALLER_EDGES = ("calls", "references", "inherits", "mixes_in")
OWN_REPO = {"ROOT", "REPO", "REPO_ROOT", "__file__"}
WIDE = ("conftest.py",)  # shapes every test
FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)


class Function(NamedTuple):
    """An outermost function or method. Nested functions belong to the one around them."""

    path: str
    name: str
    first: int
    last: int
    names: Set[str]
    texts: Set[str]
    node: ast.AST

    @property
    def id(self) -> str:
        return f"func:{self.path}:{self.name}"

    @property
    def is_test(self) -> bool:
        return bool(re.search(r"(^|/)(test_[^/]*|[^/]*_test)\.py$", self.path)) and self.name.split(".")[-1].startswith("test")

    @property
    def node_id(self) -> str:
        return f"{self.path}::{self.name.replace('.', '::')}"


def _git(root: Path, *argv: str) -> Optional[str]:
    try:
        done = subprocess.run(["git", "-c", "core.quotePath=false", *argv], cwd=root, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def _parse(text: str) -> Optional[ast.Module]:
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError):
        return None


def _words(node: ast.AST) -> Tuple[Set[str], Set[str]]:
    names: Set[str] = set()
    texts: Set[str] = set()
    for item in ast.walk(node):
        if isinstance(item, ast.Name):
            names.add(item.id)
        elif isinstance(item, ast.Attribute):
            names.add(item.attr)
        elif isinstance(item, ast.arg):  # a pytest fixture is used by its argument name
            names.add(item.arg)
        elif isinstance(item, ast.alias):
            names.add(item.name.split(".")[-1])
        elif isinstance(item, ast.Constant) and isinstance(item.value, str):
            texts.add(item.value)
    return names, texts


def functions(path: str, tree: ast.Module) -> List[Function]:
    found: List[Function] = []

    def visit(body: Iterable[ast.stmt], prefix: str) -> None:
        for node in body:
            if isinstance(node, FUNCTION):
                first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
                found.append(Function(path, prefix + node.name, first, node.end_lineno or node.lineno, *_words(node), node))
            elif isinstance(node, ast.ClassDef):
                visit(node.body, f"{prefix}{node.name}.")
            elif isinstance(node, (ast.If, ast.Try, ast.With)):
                visit([n for n in ast.iter_child_nodes(node) if isinstance(n, ast.stmt)], prefix)
    visit(tree.body, "")
    return found


def _assigned(tree: ast.Module, lines: Set[int]) -> Tuple[Set[str], bool]:
    """Names given a value on these lines outside functions, and whether anything else runs there."""
    names: Set[str] = set()
    other = False

    def visit(body: Iterable[ast.stmt], owner: str) -> None:
        nonlocal other
        for node in body:
            touched = lines & set(range(node.lineno, (node.end_lineno or node.lineno) + 1))
            if not touched or isinstance(node, (ast.Import, ast.ImportFrom, *FUNCTION)):
                continue
            if isinstance(node, ast.ClassDef):
                if touched & set(range(node.lineno, node.body[0].lineno)):
                    names.add(node.name)
                visit(node.body, node.name)
            elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                names.update(n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name))
                if owner:
                    names.add(owner)
            elif not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):  # not a docstring
                other = True
    visit(tree.body, "")
    return names, other


def changed_lines(root: Path, since: str, path: str) -> Set[int]:
    """Lines of the new file that changed; a pure deletion counts for the lines around it."""
    lines: Set[int] = set()
    for start, count in re.findall(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", _git(root, "diff", "-U0", "--no-renames", since, "--", path) or "", re.M):
        first, size = int(start), int(count or 1)
        lines.update(range(first, first + size) if size else (first, first + 1))
    return lines


def _commands(handlers: Set[str], trees: Dict[str, ast.Module]) -> Set[Tuple[int, str]]:
    """(position, word) of the commands that lead to these functions: ``if args.command == "ship"`` is position 1,
    a word chosen by any other argument is position 2, and ``{"ship": cmd_ship}`` can be either."""
    words = {(1, name[4:].replace("_", "-")) for name in handlers if name.startswith("cmd_")}
    for tree in trees.values():
        for node in ast.walk(tree):
            if isinstance(node, ast.If):
                names, texts = _words(node.test)
                if texts and "args" in names and handlers & set().union(*(_words(n)[0] for n in node.body)):
                    words |= {(1 if "command" in names else 2, text) for text in texts}
            elif isinstance(node, ast.Dict):
                for key, value in zip(node.keys, node.values):
                    if isinstance(key, ast.Constant) and isinstance(key.value, str) and handlers & _words(value)[0]:
                        words |= {(1, key.value), (2, key.value)}
    return words


def _registered(tree: ast.Module, function: Function, lines: Set[int]) -> Set[Tuple[int, str]]:
    """The commands whose arguments are declared on these lines: the nearest ``add("name")`` above each one."""
    adds = sorted((n.lineno, n.args[0].value) for n in ast.walk(tree)
                  if isinstance(n, ast.Call) and function.first <= n.lineno <= function.last and n.args
                  and getattr(n.func, "id", getattr(n.func, "attr", "")) in ("add", "add_parser")
                  and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str))
    near = {max((a for a in adds if a[0] <= line), default=None) for line in lines if function.first <= line <= function.last}
    return {(position, a[1]) for a in near if a for position in (1, 2)}


def _argv(node: ast.AST) -> Set[Tuple[int, str]]:
    """The first two command words of every list in a test, skipping options and the folder after ``-C``."""
    found: Set[Tuple[int, str]] = set()
    for item in ast.walk(node):
        if isinstance(item, ast.List):
            position, skip = 1, False
            for part in item.elts:
                text = part.value if isinstance(part, ast.Constant) and isinstance(part.value, str) else None
                if skip or text is None:
                    skip = False
                elif text.startswith("-"):
                    skip = text == "-C"
                elif text != "agtoosa" and position < 3:
                    found.add((position, text))
                    position += 1
    return found


def _from(tree: ast.Module, start: Set[str]) -> Set[str]:
    """``start`` and the module-level names that are built from it."""
    names = set(start)
    for _ in range(5):
        more = {n.id for s in tree.body if isinstance(s, ast.Assign) and names & _words(s.value)[0]
                for t in s.targets for n in ast.walk(t) if isinstance(n, ast.Name)}
        if more <= names:
            break
        names |= more
    return names


def _scans_repo(node: ast.AST, own: Set[str]) -> bool:
    """Hands this repository to a function, or walks it. Reading one named file does not count."""
    for call in (n for n in ast.walk(node) if isinstance(n, ast.Call)):
        if getattr(call.func, "attr", "") in ("rglob", "glob", "iterdir") and own & _words(call.func)[0]:
            return True
        name = getattr(call.func, "id", getattr(call.func, "attr", ""))
        if name not in ("str", "Path", "relative_to", "join", "insert", "setenv", "read", "run") and any(
                isinstance(a, ast.Name) and a.id in own for a in call.args):
            return True
    return False


def choose(root: Path, store: GraphStore, files: List[str], since: str, code: Iterable[str] = ()) -> Tuple[Optional[Dict[str, str]], str]:
    """Node id of each needed test with the reason, or ``None`` and why the graph cannot answer.

    ``code`` names the changed files that are source code; one in another language that no test names has no answer."""
    listing = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.py")
    if listing is None:
        return None, "not a git repository"
    texts: Dict[str, str] = {}
    trees: Dict[str, ast.Module] = {}
    for rel in sorted(set(filter(None, listing.split("\0")))):
        try:
            texts[rel] = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        tree = _parse(texts[rel])
        if tree:
            trees[rel] = tree
    every = {f.id: f for rel, tree in trees.items() for f in functions(rel, tree)}
    per_file: Dict[str, List[Function]] = defaultdict(list)
    for function in every.values():
        per_file[function.path].append(function)

    if not any(f.is_test for f in every.values()):
        return None, "no Python tests were found"
    own_repo: Dict[str, Set[str]] = {}  # names in a test file that stand for this repository or a reader of it
    for path in per_file:
        if path.startswith("tests/"):
            own = _from(trees[path], OWN_REPO)
            for _ in range(4):
                own |= {f.name for f in per_file[path] if "." not in f.name and not f.is_test and own & f.names}
            own_repo[path] = own

    why: Dict[str, str] = {}
    words: Dict[Tuple[int, str], str] = {}
    silent: Set[str] = set()  # functions that only declare arguments: every command passes through them
    code_changed = False

    def add(ids: Iterable[str], reason: str) -> None:
        for one in ids:
            why.setdefault(one, reason)

    def naming(names: Set[str], path: str) -> List[str]:
        """Functions that use one of these names, in this file or in a file that mentions its module."""
        stem = Path(path).stem if Path(path).stem != "__init__" else Path(path).parent.name
        near = [p for p in per_file if p == path or re.search(rf"\b{re.escape(stem)}\b", texts[p])]
        return [f.id for p in near for f in per_file[p] if names & f.names]

    for path in files:
        if Path(path).name in WIDE:
            return None, f"{path} shapes every test"
        if not path.endswith(".py") or not re.search(r"\bimport\b.*\b" + re.escape(Path(path).stem) + r"\b", "\n".join(
                t for p, t in texts.items() if p != path)):
            name = Path(path).name
            for rel in (p for p in own_repo if name in texts[p]):
                holders = {n.id for s in trees[rel].body if isinstance(s, ast.Assign) and any(name in t for t in _words(s)[1])
                           for target in s.targets for n in ast.walk(target) if isinstance(n, ast.Name)}
                holders = _from(trees[rel], holders) if holders else holders
                add((f.id for f in per_file[rel] if own_repo[rel] & f.names
                     and (any(path in t or name == t for t in f.texts) or holders & f.names)), f"reads {path}")
        if not path.endswith(".py"):
            if path in set(code) and not any(reason == f"reads {path}" for reason in why.values()):
                return None, f"no test is linked to {path}"
            continue
        old = _git(root, "show", f"{since}:{path}")
        before = _parse(old) if old is not None else None
        if path not in texts:  # deleted: its callers changed too, unless nothing called it
            code_changed = True
            continue
        if path not in trees:
            return None, f"{path} cannot be parsed"
        if before is not None and ast.dump(before) == ast.dump(trees[path]):
            continue  # comments or layout
        code_changed = True
        lines = changed_lines(root, since, path) if old is not None else set(range(1, texts[path].count("\n") + 2))
        for function in per_file[path]:
            if lines & set(range(function.first, function.last + 1)):
                declared = _registered(trees[path], function, lines) if "/cli/" in f"/{path}" else set()
                words.update(dict.fromkeys(declared, f"{path} changed"))
                if declared:
                    silent.add(function.id)
                add([function.id], f"{path} changed")
        names, other = _assigned(trees[path], lines)
        names = _from(trees[path], names) if names else names
        add(naming(names, path) if names else (), f"uses a value changed in {path}")
        if other:
            add((f.id for f in per_file[path]), f"{path} changed outside its functions")

    callers: Dict[str, Set[str]] = defaultdict(set)
    for edge in store.get_all_edges():
        if edge["edge_type"] in CALLER_EDGES:
            callers[edge["target_id"]].add(edge["source_id"])
    cli = {p: t for p, t in trees.items() if "/cli/" in f"/{p}" and not p.startswith("tests/")}
    runners = {f.id: _argv(f.node) for f in every.values()
               if f.path.startswith("tests/") and ("main" in f.names or any("agtoosa" in t for t in f.texts))}
    changed, seen = set(why), set()
    frontier = set(why)
    while frontier or words:
        seen |= frontier
        found: Dict[str, str] = {}
        for one in frontier - silent:
            if one.split(":")[1] in cli and one.endswith((":main", ":dispatch", ":build_parser")) and one not in changed:
                continue  # every command passes here; its own word finds the tests
            for caller in callers[one]:
                found.setdefault(caller, why[one])
        handlers = {one.rsplit(":", 1)[-1].split(".")[-1] for one in frontier if one.split(":")[1] in cli} - {"main", "dispatch"}
        words.update(dict.fromkeys(_commands(handlers, cli) if handlers else (), ""))
        for one, argv in runners.items() if words else ():
            hit = argv & set(words)
            if hit:
                found.setdefault(one, f"runs the command {min(hit)[1]}")
        words = {}
        for one, reason in found.items():
            why.setdefault(one, reason)
        frontier = set(found) - seen
    if code_changed:
        add((f.id for f in every.values() if f.is_test and _scans_repo(f.node, own_repo.get(f.path, OWN_REPO))), "checks this repository's own files")
    return {every[i].node_id: reason for i, reason in sorted(why.items()) if i in every and every[i].is_test}, ""
