"""Optional tree-sitter grammar adapters (DEV-065).

An adapter is used only when ``tree-sitter`` and the language grammar are importable
(``pip install 'agtoosa[grammars]'``). Otherwise ``parse_go`` returns ``None`` and the caller
falls back to the regex parser. ``active_backend`` reports what would really run, so the
capability ledger never claims a grammar backend that is not installed.
"""

from __future__ import annotations

import importlib
from typing import Any

from agtoosa.core.model import Edge, EdgeType, Node, NodeType

_PARSERS: dict[str, Any] = {}
_GRAMMAR_MODULES = {"go": "tree_sitter_go"}


def _parser_for(lang: str) -> Any | None:
    if lang in _PARSERS:
        return _PARSERS[lang]
    parser = None
    mod = _GRAMMAR_MODULES.get(lang)
    if mod:
        try:
            ts = importlib.import_module("tree_sitter")
            grammar = importlib.import_module(mod)
            parser = ts.Parser(ts.Language(grammar.language()))
        except Exception:  # missing package or ABI mismatch: fall back, never crash indexing
            parser = None
    _PARSERS[lang] = parser
    return parser


def available(lang: str) -> bool:
    return _parser_for(lang) is not None


def active_backend(lang: str) -> str:
    """The backend that will actually parse this language right now."""
    return "tree_sitter" if available(lang) else "regex_fallback"


def installed_grammars() -> list[str]:
    return sorted(lang for lang in _GRAMMAR_MODULES if available(lang))


def _first(node: Any, kind: str) -> Any | None:
    for child in node.children:
        if child.type == kind:
            return child
    return None


def _find_type_name(node: Any, src: bytes) -> str | None:
    if node.type == "type_identifier":
        return src[node.start_byte:node.end_byte].decode("utf-8", "replace")
    for child in node.children:
        found = _find_type_name(child, src)
        if found:
            return found
    return None


def _text(node: Any, src: bytes) -> str:
    return src[node.start_byte:node.end_byte].decode("utf-8", "replace")


def parse_go(content: str, rel_path: str, file_node_id: str) -> tuple[list[Node], list[Edge]] | None:
    """Tree-sitter Go extraction with receiver-qualified methods; None when unavailable."""
    parser = _parser_for("go")
    if parser is None:
        return None
    src = content.encode("utf-8")
    root = parser.parse(src).root_node
    nodes: list[Node] = []
    edges: list[Edge] = []
    package = "main"
    pkg = _first(root, "package_clause")
    if pkg is not None:
        ident = _first(pkg, "package_identifier")
        package = _text(ident, src) if ident is not None else package
    types: dict[str, str] = {}
    pending_methods: list[tuple[str, str, int]] = []

    for node in root.children:
        line = node.start_point[0] + 1
        if node.type == "import_declaration":
            for spec in _iter(node, "import_spec"):
                lit = _first(spec, "interpreted_string_literal")
                if lit is not None:
                    path = _text(lit, src).strip('"')
                    imp_id = f"import:{rel_path}:{path}"
                    nodes.append(Node(id=imp_id, name=path, node_type=NodeType.IMPORT, path=rel_path, start_line=line))
                    edges.append(Edge(source_id=file_node_id, target_id=imp_id, edge_type=EdgeType.IMPORTS))
        elif node.type == "type_declaration":
            for spec in _iter(node, "type_spec"):
                name_node = _first(spec, "type_identifier")
                kind_node = _first(spec, "struct_type") or _first(spec, "interface_type")
                if name_node is None or kind_node is None:
                    continue
                name = _text(name_node, src)
                cid = f"class:{rel_path}:{name}"
                types[name] = cid
                nodes.append(Node(id=cid, name=name, node_type=NodeType.CLASS, path=rel_path, start_line=line,
                                  metadata={"kind": "struct" if kind_node.type == "struct_type" else "interface",
                                            "package": package, "backend": "tree_sitter"}))
                edges.append(Edge(source_id=file_node_id, target_id=cid, edge_type=EdgeType.CONTAINS))
        elif node.type == "function_declaration":
            ident = _first(node, "identifier")
            if ident is not None:
                name = _text(ident, src)
                fid = f"func:{rel_path}:{name}"
                nodes.append(Node(id=fid, name=name, node_type=NodeType.FUNCTION, path=rel_path, start_line=line,
                                  metadata={"package": package, "backend": "tree_sitter"}))
                edges.append(Edge(source_id=file_node_id, target_id=fid, edge_type=EdgeType.CONTAINS))
        elif node.type == "method_declaration":
            ident = _first(node, "field_identifier")
            receiver = _first(node, "parameter_list")
            recv = _find_type_name(receiver, src) if receiver is not None else None
            if ident is not None:
                pending_methods.append((recv or "", _text(ident, src), line))

    for recv, name, line in pending_methods:
        qualified = f"{recv}.{name}" if recv else name
        fid = f"func:{rel_path}:{qualified}"
        nodes.append(Node(id=fid, name=name, node_type=NodeType.FUNCTION, path=rel_path, start_line=line,
                          metadata={"package": package, "receiver": recv, "backend": "tree_sitter"}))
        owner = types.get(recv)
        edges.append(Edge(source_id=owner or file_node_id, target_id=fid, edge_type=EdgeType.CONTAINS))
    return nodes, edges


def _iter(node: Any, kind: str):
    for child in node.children:
        if child.type == kind:
            yield child
        else:
            yield from _iter(child, kind)
