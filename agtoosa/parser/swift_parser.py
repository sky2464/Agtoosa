"""Swift extraction via tree-sitter (DEV-301).

Declarations and imports become nodes. Calls are only *recorded* here, as ``swift_call:``
placeholder edges carrying what the syntax proves about the owner; ``swift_linker`` turns them
into edges once every file is known. Without ``tree-sitter-swift`` nothing is parsed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator, List, Optional, Tuple

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.parser import grammar_adapters
from agtoosa.core import install_source
from agtoosa.parser.base import BaseParser

CALL_PREFIX = "swift_call:"
_PRIVATE = ("private", "fileprivate")
_FUNCTIONS = ("function_declaration", "init_declaration", "protocol_function_declaration")


def missing_grammar_note(root: Path) -> Optional[str]:
    """One line telling the user why Swift files were skipped, or None."""
    if grammar_adapters.available("swift"):
        return None
    from agtoosa.parser.scanner import scan_workspace
    count = sum(1 for p in scan_workspace(root) if p.suffix.lower() == ".swift")
    if not count:
        return None
    return f"{count} Swift file(s) not examined. Install the grammar: {install_source.install_hint('grammars')}"


def _text(node: Any) -> str:
    return node.text.decode("utf-8", "replace")


def _descendants(node: Any) -> Iterator[Any]:
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.children))


def _modifier_words(node: Any) -> set[str]:
    mods = next((c for c in node.children if c.type == "modifiers"), None)
    return set() if mods is None else {_text(c) for c in mods.children}


def _bound_names(node: Any) -> set[str]:
    """Every identifier this subtree binds: locals, parameters, patterns and local functions."""
    found: set[str] = set()
    for current in _descendants(node):
        if current.type in ("pattern", "switch_pattern", "capture_list_item"):
            found.update(_text(c) for c in _descendants(current) if c.type == "simple_identifier")
        elif current.type in ("parameter", "lambda_parameter"):
            found.update(_text(c) for c in current.children if c.type == "simple_identifier")
        elif current.type == "function_declaration" and current is not node:
            ident = current.child_by_field_name("name")
            if ident is not None:
                found.add(_text(ident))
        elif current.type == "type_parameter":
            found.update(_text(c) for c in current.children if c.type == "type_identifier")
        for index, child in enumerate(current.children):
            if current.field_name_for_child(index) == "bound_identifier":
                found.add(_text(child))
    return found


def _parameters(node: Any) -> list[list[Any]]:
    """[label, has_default, variadic] for each parameter; label "_" means unlabeled."""
    params: list[list[Any]] = []
    children = node.children
    for index, child in enumerate(children):
        if child.type == "parameter":
            label = child.child_by_field_name("external_name") or child.child_by_field_name("name")
            params.append([_text(label) if label is not None else "_", False, "..." in _text(child)])
        elif child.type == "=" and params:
            params[-1][1] = True
        elif child.type == "..." and params:
            params[-1][2] = True
    return params


def _call_labels(suffix: Any) -> tuple[list[str], int]:
    labels: list[str] = []
    trailing = 0
    for child in suffix.children:
        if child.type == "value_arguments":
            for arg in child.children:
                if arg.type == "value_argument":
                    label = next((c for c in arg.children if c.type == "value_argument_label"), None)
                    labels.append(_text(label) if label is not None else "_")
        elif child.type == "lambda_literal":
            trailing += 1
    return labels, trailing


def _dotted(node: Any) -> Optional[list[str]]:
    """``A.B`` as ["A", "B"] when every part is a capitalized name; else None."""
    if node.type == "simple_identifier":
        text = _text(node)
        return [text] if text[:1].isupper() else None
    if node.type == "navigation_expression":
        target, suffix = node.child_by_field_name("target"), node.child_by_field_name("suffix")
        head = _dotted(target) if target is not None else None
        last = suffix.child_by_field_name("suffix") if suffix is not None else None
        if head and last is not None and _text(last)[:1].isupper():
            return head + [_text(last)]
    return None


def _describe_call(node: Any) -> Optional[dict[str, Any]]:
    """What the syntax proves about a call's target; None when the receiver is unknown."""
    if len(node.children) < 2 or node.children[-1].type != "call_suffix":
        return None
    callee, suffix = node.children[0], node.children[-1]
    labels, trailing = _call_labels(suffix)
    base = {"labels": labels, "trailing": trailing}
    if callee.type == "simple_identifier":
        name = _text(callee)
        if name[:1].isupper():
            return {**base, "mode": "ctor", "type": [name]}
        return {**base, "mode": "bare", "name": name}
    if callee.type != "navigation_expression":
        return None
    target, nav = callee.child_by_field_name("target"), callee.child_by_field_name("suffix")
    member = nav.child_by_field_name("suffix") if nav is not None else None
    if target is None or member is None:
        return None
    name = _text(member)
    if name[:1].isupper():
        parts = _dotted(callee)
        return {**base, "mode": "ctor", "type": parts} if parts else None
    if target.type == "self_expression" or _text(target) == "Self":
        return {**base, "mode": "self", "name": name, "upper": _text(target) == "Self"}
    parts = _dotted(target)
    return {**base, "mode": "typed", "name": name, "type": parts} if parts else None


class _Extractor:
    def __init__(self, rel_path: str, name: str):
        self.rel = rel_path
        self.file_id = f"file:{rel_path}"
        self.file_node = Node(id=self.file_id, name=name, node_type=NodeType.FILE, path=rel_path,
                              metadata={"language": "swift"})
        self.nodes: list[Node] = [self.file_node]
        self.edges: list[Edge] = []
        self.counts: dict[str, int] = {}
        self.types: dict[str, Node] = {}

    def unique_id(self, base: str) -> str:
        self.counts[base] = self.counts.get(base, 0) + 1
        return base if self.counts[base] == 1 else f"{base}#{self.counts[base]}"

    def walk(self, root: Any) -> None:
        # (node, enclosing type name, enclosing type node id, names bound by generics)
        stack: list[tuple[Any, Optional[str], str]] = [(c, None, self.file_id) for c in reversed(root.children)]
        while stack:
            node, scope, owner_id = stack.pop()
            kind = node.type
            if kind == "import_declaration":
                self.add_import(node)
            elif kind in ("class_declaration", "protocol_declaration"):
                scope, owner_id, body = self.add_type(node, scope, owner_id)
                if body is not None:
                    stack.extend((c, scope, owner_id) for c in reversed(body.children))
            elif kind in _FUNCTIONS:
                self.add_function(node, scope, owner_id)
            elif kind == "property_declaration":
                self.add_property(node, scope, owner_id)
            elif kind == "typealias_declaration":
                self.note_member(scope, node.child_by_field_name("name"))
            elif kind not in ("comment", "multiline_comment"):
                stack.extend((c, scope, owner_id) for c in reversed(node.children))

    def add_import(self, node: Any) -> None:
        ident = next((c for c in node.children if c.type == "identifier"), None)
        if ident is None:
            return
        module = _text(ident)
        import_id = self.unique_id(f"import:{self.rel}:{module}")
        self.nodes.append(Node(id=import_id, name=module, node_type=NodeType.IMPORT, path=self.rel,
                               start_line=node.start_point[0] + 1, metadata={"language": "swift"}))
        self.edges.append(Edge(source_id=self.file_id, target_id=import_id, edge_type=EdgeType.IMPORTS))

    def add_type(self, node: Any, scope: Optional[str], owner_id: str):
        ident = node.child_by_field_name("name")
        body = node.child_by_field_name("body")
        if ident is None:
            return scope, owner_id, body
        keyword = next((c.type for c in node.children
                        if c.type in ("class", "struct", "enum", "actor", "extension", "protocol")), "class")
        inherits = any(c.type == "inheritance_specifier" for c in node.children)
        if keyword == "extension":
            name = ".".join(_text(c) for c in ident.children if c.type == "type_identifier") or _text(ident)
            if inherits:
                self.file_node.metadata.setdefault("swift_conforming", []).append(name)
            return name, self.types[name].id if name in self.types else self.file_id, body
        name = f"{scope}.{_text(ident)}" if scope else _text(ident)
        type_id = self.unique_id(f"class:{self.rel}:{name}")
        type_node = Node(id=type_id, name=name, node_type=NodeType.CLASS, path=self.rel,
                         start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                         metadata={"language": "swift", "kind": keyword, "inherits": inherits,
                                   "private": bool(_modifier_words(node) & set(_PRIVATE)), "members": []})
        self.types[name] = type_node
        self.nodes.append(type_node)
        self.edges.append(Edge(source_id=owner_id, target_id=type_id, edge_type=EdgeType.CONTAINS))
        return name, type_id, body

    def note_member(self, scope: Optional[str], ident: Any) -> None:
        """Remember a property or typealias name: it shadows same-named functions and types."""
        if ident is None:
            return
        key = scope or ""
        members = self.file_node.metadata.setdefault("swift_members", {}).setdefault(key, [])
        if _text(ident) not in members:
            members.append(_text(ident))

    def add_property(self, node: Any, scope: Optional[str], owner_id: str) -> None:
        for index, child in enumerate(node.children):
            if node.field_name_for_child(index) == "name":
                for ident in _descendants(child):
                    if ident.type == "simple_identifier":
                        self.note_member(scope, ident)
        words = _modifier_words(node)
        self.record_calls(node, owner_id, scope, bool(words & {"static", "class"}), set())

    def add_function(self, node: Any, scope: Optional[str], owner_id: str) -> None:
        if node.type == "init_declaration":
            short = "init"
        else:
            ident = node.child_by_field_name("name")
            if ident is None:
                return
            short = _text(ident)
        name = f"{scope}.{short}" if scope else short
        func_id = self.unique_id(f"func:{self.rel}:{name}")
        words = _modifier_words(node)
        static = bool(words & {"static", "class"})
        self.nodes.append(Node(
            id=func_id, name=name, node_type=NodeType.FUNCTION, path=self.rel,
            start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
            metadata={"language": "swift", "class": scope or "", "short": short, "static": static,
                      "private": bool(words & set(_PRIVATE)), "params": _parameters(node)}))
        self.edges.append(Edge(source_id=owner_id, target_id=func_id, edge_type=EdgeType.CONTAINS))
        self.record_calls(node, func_id, scope, static, _bound_names(node))

    def record_calls(self, node: Any, source_id: str, scope: Optional[str], static: bool, bound: set[str]) -> None:
        bound = bound | _bound_names(node)
        seen: set[str] = set()
        for current in _descendants(node):
            if current.type != "call_expression":
                continue
            call = _describe_call(current)
            if call is None:
                continue
            head = call["type"][0] if "type" in call else call["name"] if call["mode"] == "bare" else None
            if head in bound:
                continue
            call.update(scope=scope or "", static=static)
            key = ":".join([call["mode"], ".".join(call.get("type", [])), call.get("name", ""),
                            ",".join(call["labels"]), str(call["trailing"]), str(int(static))])
            if key not in seen:
                seen.add(key)
                self.edges.append(Edge(source_id=source_id, target_id=CALL_PREFIX + key,
                                       edge_type=EdgeType.CALLS, provenance="inferred", metadata=call))


class SwiftParser(BaseParser):
    """Swift files, only when the optional grammar is installed."""

    def can_parse(self, file_path: Path) -> bool:
        return file_path.suffix.lower() == ".swift" and grammar_adapters.available("swift")

    def parse(self, file_path: Path, workspace_root: Path) -> Tuple[List[Node], List[Edge]]:
        rel_path = file_path.relative_to(workspace_root).as_posix()
        root = grammar_adapters._parser_for("swift").parse(file_path.read_bytes()).root_node
        extractor = _Extractor(rel_path, file_path.name)
        if root.has_error:
            extractor.file_node.metadata["syntax_error_lines"] = sorted(
                {n.start_point[0] + 1 for n in _descendants(root) if n.type == "ERROR" or n.is_missing})
        extractor.walk(root)
        return extractor.nodes, extractor.edges
