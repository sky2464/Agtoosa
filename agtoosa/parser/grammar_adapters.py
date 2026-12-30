"""Optional tree-sitter grammar adapters (DEV-065).

An adapter is used only when ``tree-sitter`` and the language grammar are importable
(``pip install 'agtoosa[grammars]'``). Otherwise ``parse_go`` returns ``None`` and the caller
falls back to the regex parser. ``active_backend`` reports what would really run, so the
capability ledger never claims a grammar backend that is not installed.
"""

from __future__ import annotations

import importlib
import warnings
from dataclasses import dataclass
from typing import Any

from agtoosa.core.model import Edge, EdgeType, Node, NodeType

_PARSERS: dict[str, Any] = {}
# language key -> (module, attribute returning the grammar capsule)
_GRAMMAR_MODULES = {
    "go": ("tree_sitter_go", "language"),
    "javascript": ("tree_sitter_javascript", "language"),
    "typescript": ("tree_sitter_typescript", "language_typescript"),
    "tsx": ("tree_sitter_typescript", "language_tsx"),
    "rust": ("tree_sitter_rust", "language"),
    "java": ("tree_sitter_java", "language"),
    "csharp": ("tree_sitter_c_sharp", "language"),
    "cpp": ("tree_sitter_cpp", "language"),
    "shell": ("tree_sitter_bash", "language"),
    "kotlin": ("tree_sitter_kotlin", "language"),
    "sql": ("tree_sitter_sql", "language"),
    "dockerfile": ("tree_sitter_dockerfile", "language"),
    "swift": ("tree_sitter_swift", "language"),
}
# Capability family -> grammar keys that must all be importable for the grammar backend to be reported.
FAMILY_GRAMMARS = {"go": ("go",), "javascript_typescript": ("javascript", "typescript", "tsx"),
                   "rust": ("rust",), "csharp": ("csharp",), "cpp": ("cpp",), "shell": ("shell",),
                   "jvm": ("java", "kotlin"), "sql": ("sql",), "dockerfile": ("dockerfile",),
                   "swift": ("swift",), "ruby": ("ruby",), "php": ("php",), "scala": ("scala",)}
# Families where one grammar covers only part of the family. jvm is full when both Java and Kotlin import.
PARTIAL_FAMILIES = {"jvm": (("java", "java"), ("kotlin", "kotlin"))}  # family -> ((grammar key, label), ...)


def _parser_for(lang: str) -> Any | None:
    if lang in _PARSERS:
        return _PARSERS[lang]
    parser = None
    mod = _GRAMMAR_MODULES.get(lang)
    if mod:
        try:
            ts = importlib.import_module("tree_sitter")
            grammar = importlib.import_module(mod[0])
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", DeprecationWarning)  # old grammars return an int ABI pointer
                parser = ts.Parser(ts.Language(getattr(grammar, mod[1])()))
        except Exception:  # missing package or ABI mismatch: fall back, never crash indexing
            parser = None
    _PARSERS[lang] = parser
    return parser


def available(family: str) -> bool:
    keys = FAMILY_GRAMMARS.get(family, ())
    return bool(keys) and all(_parser_for(k) is not None for k in keys)


def active_backend(lang: str) -> str:
    """The backend that will actually parse this language right now."""
    if lang in FAMILY_GRAMMARS:
        return "tree_sitter" if available(lang) else "regex_fallback"
    return "tree_sitter" if _parser_for(lang) is not None else "regex_fallback"


def partial_coverage(family: str) -> str | None:
    """Label of the sub-language handled by a grammar when the family is only partly covered."""
    entries = PARTIAL_FAMILIES.get(family)
    if not entries or available(family):
        return None
    for key, label in entries:
        if _parser_for(key) is not None:
            return label
    return None


def installed_grammars() -> list[str]:
    return sorted([f for f in FAMILY_GRAMMARS if available(f)] + [f for f in PARTIAL_FAMILIES if partial_coverage(f)])


def grammar_versions() -> dict[str, str | None]:
    """Installed tree-sitter core and grammar versions, with None for missing modules."""
    from importlib import metadata
    out: dict[str, str | None] = {}
    try:
        out["tree-sitter"] = metadata.version("tree-sitter")
    except Exception:
        out["tree-sitter"] = None
    for key, (module, _) in sorted(_GRAMMAR_MODULES.items()):
        if _parser_for(key) is None:
            out[key] = None
            continue
        try:
            out[key] = metadata.version(module.replace("_", "-"))
        except Exception:
            out[key] = "unknown"
    return out


def grammar_details(family: str) -> list[dict[str, Any]]:
    """Per-family grammar selection: which modules are installed and at what version."""
    keys = FAMILY_GRAMMARS.get(family) or tuple(k for k, _ in PARTIAL_FAMILIES.get(family, ()))
    versions = grammar_versions()
    details = []
    for key in keys:
        module = _GRAMMAR_MODULES.get(key, (None, None))[0]
        details.append({
            "language": key,
            "module": module,
            "installed": _parser_for(key) is not None,
            "version": versions.get(key),
        })
    return details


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


def _sql_object_name(node: Any, src: bytes) -> tuple[str, str]:
    """(name, schema) from an object_reference, stripping identifier quotes."""
    parts = [p.strip('`"[]') for p in _text(node, src).split(".")]
    return parts[-1], (parts[-2] if len(parts) > 1 else "")


def parse_sql(content: str, rel_path: str, file_node_id: str) -> tuple[list[Node], list[Edge]] | None:
    """SQL tables, views and REFERENCES edges via tree-sitter; None when unavailable.

    Comments and string literals never create objects. Schema metadata comes from qualified names.
    Unsupported DDL leaves grammar ERROR nodes but the rest of the file is still extracted.
    """
    parser = _parser_for("sql")
    if parser is None:
        return None
    src = content.encode("utf-8")
    root = parser.parse(src).root_node
    nodes: list[Node] = []
    edges: list[Edge] = []
    seen: set[str] = set()
    refs: set[str] = set()

    def walk(node: Any) -> None:
        if node.type in ("create_table", "create_view", "create_materialized_view"):
            ref = next((c for c in node.children if c.type == "object_reference"), None)
            if ref is not None:
                name, schema = _sql_object_name(ref, src)
                kind = "table" if node.type == "create_table" else "view"
                nid = f"class:{rel_path}:{name}"
                if name and nid not in seen:
                    seen.add(nid)
                    nodes.append(Node(id=nid, name=name, node_type=NodeType.CLASS, path=rel_path,
                                      start_line=node.start_point[0] + 1,
                                      metadata={"kind": kind, "schema": schema or "public", "backend": "tree_sitter"}))
                    edges.append(Edge(source_id=file_node_id, target_id=nid, edge_type=EdgeType.CONTAINS))
        elif node.type == "keyword_references":
            sib = node.next_named_sibling
            while sib is not None and sib.type != "object_reference":
                sib = sib.next_named_sibling
            if sib is not None:
                target, _ = _sql_object_name(sib, src)
                if target and target not in refs:
                    refs.add(target)
                    edges.append(Edge(source_id=file_node_id, target_id=f"class:{target}",
                                      edge_type=EdgeType.REFERENCES, provenance="unresolved"))
        for child in node.children:
            walk(child)

    walk(root)
    return nodes, edges


def parse_dockerfile(content: str, rel_path: str, file_node_id: str) -> tuple[list[Node], list[Edge]] | None:
    """Dockerfile stages and base-image imports via tree-sitter; None when unavailable.

    Only FROM instructions create imports/stages; comments, RUN strings and ARG values cannot.
    """
    parser = _parser_for("dockerfile")
    if parser is None:
        return None
    src = content.encode("utf-8")
    root = parser.parse(src).root_node
    nodes: list[Node] = []
    edges: list[Edge] = []
    seen: set[str] = set()
    for instr in root.children:
        if instr.type != "from_instruction":
            continue
        image = next((c for c in instr.children if c.type == "image_spec"), None)
        alias = next((c for c in instr.children if c.type == "image_alias"), None)
        if image is None:
            continue
        base = _text(image, src).strip()
        line = instr.start_point[0] + 1
        imp_id = f"import:{rel_path}:{base}"
        stage = _text(alias, src).strip() if alias is not None else None
        if imp_id not in seen:
            seen.add(imp_id)
            nodes.append(Node(id=imp_id, name=base, node_type=NodeType.IMPORT, path=rel_path, start_line=line,
                              metadata={"stage": stage or "base", "backend": "tree_sitter"}))
            edges.append(Edge(source_id=file_node_id, target_id=imp_id, edge_type=EdgeType.IMPORTS))
        if stage:
            stage_id = f"class:{rel_path}:{stage}"
            if stage_id not in seen:
                seen.add(stage_id)
                nodes.append(Node(id=stage_id, name=stage, node_type=NodeType.CLASS, path=rel_path,
                                  start_line=line,
                                  metadata={"kind": "build_stage", "backend": "tree_sitter"}))
                edges.append(Edge(source_id=file_node_id, target_id=stage_id, edge_type=EdgeType.CONTAINS))
    return nodes, edges


def parse_shell(content: str, rel_path: str, file_node_id: str) -> tuple[list[Node], list[Edge]] | None:
    """Shell function definitions via tree-sitter; None when unavailable.

    Both ``name() { ... }`` and ``function name { ... }`` are function_definition nodes. Comments
    and string literals never produce symbols. Source imports stay with the regex extractor.
    """
    parser = _parser_for("shell")
    if parser is None:
        return None
    src = content.encode("utf-8")
    root = parser.parse(src).root_node
    nodes: list[Node] = []
    edges: list[Edge] = []
    seen: set[str] = set()

    def walk(node: Any) -> None:
        if node.type == "function_definition":
            ident = node.child_by_field_name("name")
            if ident is not None:
                name = _text(ident, src)
                fid = f"func:{rel_path}:{name}"
                if name and fid not in seen:
                    seen.add(fid)
                    nodes.append(Node(id=fid, name=name, node_type=NodeType.FUNCTION, path=rel_path,
                                      start_line=node.start_point[0] + 1,
                                      metadata={"language": "shell", "backend": "tree_sitter"}))
                    edges.append(Edge(source_id=file_node_id, target_id=fid, edge_type=EdgeType.CONTAINS))
        for child in node.children:
            walk(child)

    walk(root)
    return nodes, edges


def syntax_error_lines(content: str, lang: str) -> list[int]:
    """Line numbers of ERROR/missing nodes in the grammar parse tree (empty when unavailable)."""
    parser = _parser_for(lang)
    if parser is None:
        return []
    root = parser.parse(content.encode("utf-8")).root_node
    lines: set[int] = set()

    def walk(node: Any) -> None:
        if node.type == "ERROR" or node.is_missing:
            lines.add(node.start_point[0] + 1)
        for child in node.children:
            walk(child)

    walk(root)
    return sorted(lines)[:50]


def _iter(node: Any, kind: str):
    for child in node.children:
        if child.type == kind:
            yield child
        else:
            yield from _iter(child, kind)


_FUNC_VALUES = ("arrow_function", "function_expression", "function", "generator_function")


def parse_js_ts_declarations(content: str, rel_path: str, file_node_id: str, suffix: str):
    """Classes, methods, functions and function-valued consts via tree-sitter, or None.

    Comments and string literals can never produce symbols. Methods are ``Class.method`` and
    owned by their class. Imports and framework semantics stay with the regex extractors.
    """
    key = "tsx" if suffix in (".tsx",) else "typescript" if suffix in (".ts", ".mts", ".cts") else "javascript"
    parser = _parser_for(key)
    if parser is None:
        return None
    src = content.encode("utf-8")
    root = parser.parse(src).root_node
    nodes: list[Node] = []
    edges: list[Edge] = []
    seen: set[str] = set()

    def add(node_id: str, name: str, ntype: Any, line: int, owner: str, meta: dict | None = None) -> None:
        if node_id in seen:
            return
        seen.add(node_id)
        nodes.append(Node(id=node_id, name=name, node_type=ntype, path=rel_path, start_line=line,
                          metadata={**(meta or {}), "backend": "tree_sitter"}))
        edges.append(Edge(source_id=owner, target_id=node_id, edge_type=EdgeType.CONTAINS))

    def walk(node: Any, cls: str | None, fn: str | None = None) -> None:
        line = node.start_point[0] + 1
        t = node.type
        if t in ("class_declaration", "abstract_class_declaration"):
            ident = node.child_by_field_name("name")
            if ident is not None:
                name = _text(ident, src)
                cid = f"class:{rel_path}:{name}"
                meta = {}
                heritage = _first(node, "class_heritage")
                ext = _first(heritage, "extends_clause") if heritage is not None else None
                base = None
                if ext is not None:
                    value = ext.child_by_field_name("value") or _first(ext, "identifier")
                    base = _text(value, src) if value is not None else None
                elif heritage is not None:  # javascript grammar: heritage holds the expression directly
                    value = _first(heritage, "identifier")
                    base = _text(value, src) if value is not None else None
                if base:
                    meta["extends"] = base
                add(cid, name, NodeType.CLASS, line, file_node_id, meta)
                if base:
                    edges.append(Edge(source_id=cid, target_id=f"type:{base}", edge_type=EdgeType.INHERITS,
                                      provenance="inferred"))
                body = node.child_by_field_name("body")
                for child in (body.children if body is not None else []):
                    walk(child, name, fn)
                return
        elif t == "method_definition" and cls:
            ident = node.child_by_field_name("name")
            if ident is not None:
                mname = _text(ident, src)
                add(f"func:{rel_path}:{cls}.{mname}", mname, NodeType.FUNCTION, line, f"class:{rel_path}:{cls}",
                    {"class": cls})
        elif t == "function_declaration" or t == "generator_function_declaration":
            ident = node.child_by_field_name("name")
            if ident is not None:
                fname = _text(ident, src)
                fid = f"func:{rel_path}:{fname}"
                add(fid, fname, NodeType.FUNCTION, line, fn or file_node_id)
                fn = fid  # nested functions are owned by their enclosing function
        elif t == "variable_declarator":
            ident, value = node.child_by_field_name("name"), node.child_by_field_name("value")
            if ident is not None and ident.type == "identifier" and value is not None and value.type in _FUNC_VALUES:
                fname = _text(ident, src)
                fid = f"func:{rel_path}:{fname}"
                add(fid, fname, NodeType.FUNCTION, line, fn or file_node_id, {"style": "arrow"})
                fn = fid
        for child in node.children:
            walk(child, cls, fn)

    walk(root, None)
    return nodes, edges


@dataclass
class JsTsModuleScan:
    nodes: list
    edges: list
    syntax_error_lines: list
    dynamic_imports: list  # line numbers of require(expr) / import(expr) with a non-literal argument


def _string_value(node: Any, src: bytes) -> str | None:
    if node is None or node.type not in ("string", "template_string"):
        return None
    if node.type == "template_string" and any(c.type == "template_substitution" for c in node.children):
        return None
    return _text(node, src).strip("`'\"")


def _callee_name(fn: Any, src: bytes, cls: str | None, declared: set[str], rel_path: str) -> str | None:
    """Call target we can name without guessing the receiver type.

    Bare ``f()`` becomes a name reference; ``this.m()`` binds to ``Class.m`` only when that method is
    declared in this file. ``obj.m()`` is skipped: its receiver type is unknown, and name matching it
    to any method called ``m`` produces false edges and false cycles.
    """
    if fn.type == "identifier":
        return f"func_call:{_text(fn, src)}"
    if fn.type == "member_expression" and cls:
        obj, prop = fn.child_by_field_name("object"), fn.child_by_field_name("property")
        if obj is not None and obj.type == "this" and prop is not None:
            target = f"func:{rel_path}:{cls}.{_text(prop, src)}"
            return target if target in declared else None
    return None


def scan_js_ts_module(content: str, rel_path: str, file_node_id: str, suffix: str) -> JsTsModuleScan | None:
    """Imports, dynamic imports, call edges and syntax errors from the tree; None if unavailable.

    Imports in comments and strings are never produced. ``require(expr)``/``import(expr)`` with a
    non-literal argument yield a ``<dynamic>`` import marked unresolved. Calls made from inside a
    callback argument are tagged ``deferred`` (they run later, so they are not synchronous edges
    for cycle reasoning) and are attributed to the nearest enclosing named function.
    """
    key = "tsx" if suffix == ".tsx" else "typescript" if suffix in (".ts", ".mts", ".cts") else "javascript"
    parser = _parser_for(key)
    if parser is None:
        return None
    src = content.encode("utf-8")
    root = parser.parse(src).root_node
    decl = parse_js_ts_declarations(content, rel_path, file_node_id, suffix)
    declared = {n.id for n in decl[0]} if decl else set()
    nodes: list[Node] = []
    edges: list[Edge] = []
    errors: list[int] = []
    dynamic: list[int] = []
    seen_imports: set[tuple[str, str]] = set()
    seen_calls: set[tuple[str, str, bool]] = set()

    def add_import(module: str, line: int, type_only: bool = False, dynamic_call: bool = False) -> None:
        etype = EdgeType.TYPE_DEPENDS_ON if type_only else EdgeType.IMPORTS
        if (module, etype.value) in seen_imports:
            return
        seen_imports.add((module, etype.value))
        iid = f"import:{rel_path}:{module}"
        if not any(n.id == iid for n in nodes):
            nodes.append(Node(id=iid, name=module, node_type=NodeType.IMPORT, path=rel_path, start_line=line,
                              metadata={"is_type_only": type_only, "backend": "tree_sitter",
                                        **({"dynamic": True} if dynamic_call else {})}))
        edges.append(Edge(source_id=file_node_id, target_id=iid, edge_type=etype,
                          metadata={"type_only": type_only, **({"dynamic": True} if dynamic_call else {})}))

    def add_dynamic_unresolved(line: int) -> None:
        dynamic.append(line)
        iid = f"import:{rel_path}:<dynamic>@L{line}#{len(dynamic)}"
        nodes.append(Node(id=iid, name="<dynamic>", node_type=NodeType.IMPORT, path=rel_path, start_line=line,
                          metadata={"dynamic": True, "unresolved": True, "backend": "tree_sitter"}))
        edges.append(Edge(source_id=file_node_id, target_id=iid, edge_type=EdgeType.IMPORTS,
                          metadata={"dynamic": True, "unresolved": True}))

    def walk(node: Any, owner: str | None, cls: str | None, deferred: bool) -> None:
        t = node.type
        line = node.start_point[0] + 1
        if t == "ERROR" or node.is_missing:
            errors.append(line)
        if t in ("import_statement", "export_statement"):
            source = node.child_by_field_name("source")
            mod = _string_value(source, src)
            if mod is not None:
                type_only = any(c.type == "type" for c in node.children)
                add_import(mod, line, type_only)
        elif t == "call_expression":
            fn = node.child_by_field_name("function")
            args = node.child_by_field_name("arguments")
            first = args.named_children[0] if args is not None and args.named_children else None
            is_require = fn is not None and fn.type == "identifier" and _text(fn, src) == "require"
            is_dyn_import = fn is not None and fn.type == "import"
            if is_require or is_dyn_import:
                mod = _string_value(first, src)
                if mod is not None:
                    add_import(mod, line, dynamic_call=is_dyn_import)
                else:
                    add_dynamic_unresolved(line)
            elif owner and fn is not None:
                name = _callee_name(fn, src, cls, declared, rel_path)
                if name and (owner, name, deferred) not in seen_calls:
                    seen_calls.add((owner, name, deferred))
                    edges.append(Edge(source_id=owner, target_id=name, edge_type=EdgeType.CALLS,
                                      metadata={"deferred": True} if deferred else {}))
            # arguments that are function literals run later: descend with deferred=True
            for child in node.children:
                if args is not None and child == args:
                    for a in args.children:
                        walk(a, owner, cls, deferred or a.type in _FUNC_VALUES)
                else:
                    walk(child, owner, cls, deferred)
            return
        elif t in ("class_declaration", "abstract_class_declaration"):
            ident = node.child_by_field_name("name")
            cname = _text(ident, src) if ident is not None else None
            for child in node.children:
                walk(child, owner, cname or cls, deferred)
            return
        elif t == "method_definition" and cls:
            ident = node.child_by_field_name("name")
            if ident is not None:
                for child in node.children:
                    walk(child, f"func:{rel_path}:{cls}.{_text(ident, src)}", cls, False)
                return
        elif t in ("function_declaration", "generator_function_declaration"):
            ident = node.child_by_field_name("name")
            if ident is not None:
                for child in node.children:
                    walk(child, f"func:{rel_path}:{_text(ident, src)}", cls, False)
                return
        elif t == "variable_declarator":
            ident, value = node.child_by_field_name("name"), node.child_by_field_name("value")
            if ident is not None and ident.type == "identifier" and value is not None and value.type in _FUNC_VALUES:
                fid = f"func:{rel_path}:{_text(ident, src)}"
                for child in node.children:
                    if child == value:  # the named function body itself is synchronous code of fid
                        for grand in child.children:
                            walk(grand, fid, cls, False)
                    else:
                        walk(child, fid, cls, False)
                return
        elif t in _FUNC_VALUES:
            deferred = True  # anonymous callbacks and handlers run later
        for child in node.children:
            walk(child, owner, cls, deferred)

    walk(root, None, None, False)
    return JsTsModuleScan(nodes, edges, sorted(set(errors))[:50], dynamic)


# (type-like node kinds, function-like node kinds) per language key.
_CLASSLIKE = {
    "rust": (("struct_item", "enum_item", "trait_item"), ("function_item",)),
    "java": (("class_declaration", "interface_declaration", "enum_declaration", "record_declaration"),
             ("method_declaration", "constructor_declaration")),
    "csharp": (("class_declaration", "struct_declaration", "interface_declaration", "record_declaration",
                "enum_declaration"), ("method_declaration", "constructor_declaration")),
    "cpp": (("class_specifier", "struct_specifier"), ("function_definition",)),
    "kotlin": (("class_declaration", "object_declaration"), ("function_declaration",)),
}


_KIND_LABEL = {"struct_item": "struct", "struct_specifier": "struct", "struct_declaration": "struct",
               "enum_item": "enum", "enum_declaration": "enum", "trait_item": "trait",
               "interface_declaration": "interface", "record_declaration": "record",
               "object_declaration": "object"}


def _cpp_function_name(node: Any, src: bytes) -> tuple[str | None, str | None]:
    """(owner class from `Class::name`, function name) for a C++ function_definition."""
    decl = node.child_by_field_name("declarator")
    while decl is not None and decl.type in ("pointer_declarator", "reference_declarator", "parenthesized_declarator"):
        decl = decl.child_by_field_name("declarator") or next((c for c in decl.children if c.is_named), None)
    if decl is not None and decl.type == "function_declarator":
        decl = decl.child_by_field_name("declarator")
    if decl is None:
        return None, None
    if decl.type == "qualified_identifier":
        scope, name = decl.child_by_field_name("scope"), decl.child_by_field_name("name")
        return (_text(scope, src) if scope is not None else None), (_text(name, src) if name is not None else None)
    if decl.type in ("identifier", "field_identifier", "operator_name", "destructor_name"):
        return None, _text(decl, src)
    return None, None


def parse_class_like(lang: str, content: str, rel_path: str, file_node_id: str):
    """Classes/structs/traits/objects and methods (``Type.method``) via tree-sitter for Rust, Java, C#, C++, Kotlin.

    Comments and string literals cannot create symbols. Rust ``impl X`` methods are qualified by ``X``;
    C++ out-of-class ``X::m`` definitions are qualified by ``X``. Kotlin companion-object methods stay
    owned by their enclosing class. Returns None when the grammar is missing.
    """
    parser = _parser_for(lang)
    if parser is None or lang not in _CLASSLIKE:
        return None
    type_kinds, func_kinds = _CLASSLIKE[lang]
    src = content.encode("utf-8")
    root = parser.parse(src).root_node
    nodes: list[Node] = []
    edges: list[Edge] = []
    classes: dict[str, str] = {}
    methods: list[tuple[str | None, str, int]] = []

    def walk(node: Any, cls: str | None) -> None:
        t, line = node.type, node.start_point[0] + 1
        if t in type_kinds:
            body = node.child_by_field_name("body") or next(
                (c for c in node.children if c.type in ("field_declaration_list", "declaration_list", "class_body")), None)
            ident = node.child_by_field_name("name")
            if ident is not None and (lang != "cpp" or body is not None):
                name = _text(ident, src)
                cid = f"class:{rel_path}:{name}"
                if cid not in classes.values():
                    classes[name] = cid
                    kind = _KIND_LABEL.get(t, "class")
                    if lang == "kotlin" and any(c.type == "interface" for c in node.children):
                        kind = "interface"
                    nodes.append(Node(id=cid, name=name, node_type=NodeType.CLASS, path=rel_path, start_line=line,
                                      metadata={"kind": kind, "backend": "tree_sitter"}))
                    owner_id = classes.get(cls, file_node_id) if cls else file_node_id  # nested types belong to the outer type
                    edges.append(Edge(source_id=owner_id, target_id=cid, edge_type=EdgeType.CONTAINS))
                for child in node.children:
                    walk(child, name)
                return
        elif lang == "rust" and t == "impl_item":
            typ = node.child_by_field_name("type")
            owner = _find_type_name(typ, src) if typ is not None else None
            for child in node.children:
                walk(child, owner or cls)
            return
        elif t in func_kinds:
            if lang == "cpp":
                scope, name = _cpp_function_name(node, src)
                owner = (scope.split("::")[-1] if scope else None) or cls
            else:
                ident = node.child_by_field_name("name")
                name = _text(ident, src) if ident is not None else None
                owner = cls
            if name:
                methods.append((owner, name, line))
            return  # nested functions/lambdas are not separate symbols
        for child in node.children:
            walk(child, cls)

    walk(root, None)
    counts: dict[str, int] = {}
    for owner, name, line in methods:
        qualified = f"{owner}.{name}" if owner else name
        base_id = f"func:{rel_path}:{qualified}"
        counts[base_id] = counts.get(base_id, 0) + 1
        fid = base_id if counts[base_id] == 1 else f"{base_id}#{counts[base_id]}"
        meta: dict[str, Any] = {"backend": "tree_sitter"}
        if owner:
            meta["class"] = owner
        if counts[base_id] > 1:
            meta["overload"] = counts[base_id]
        nodes.append(Node(id=fid, name=name, node_type=NodeType.FUNCTION, path=rel_path, start_line=line,
                          metadata=meta))
        edges.append(Edge(source_id=classes.get(owner or "", file_node_id), target_id=fid, edge_type=EdgeType.CONTAINS))
    return nodes, edges


# --- DEV-320: ten optional grammar languages with truthful availability ----------------------
for _key, _mod in {
    "c": ("tree_sitter_c", "language"),
    "ruby": ("tree_sitter_ruby", "language"),
    "php": ("tree_sitter_php", "language_php"),
    "scala": ("tree_sitter_scala", "language"),
}.items():
    _GRAMMAR_MODULES.setdefault(_key, _mod)

# language -> (type kinds, function kinds, import kinds)
DECLARATION_KINDS: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "go": (("type_spec",), ("function_declaration", "method_declaration"), ("import_spec",)),
    "rust": (("struct_item", "enum_item", "trait_item"), ("function_item",), ("use_declaration",)),
    "java": (("class_declaration", "interface_declaration", "enum_declaration", "record_declaration"),
             ("method_declaration", "constructor_declaration"), ("import_declaration",)),
    "kotlin": (("class_declaration", "object_declaration"), ("function_declaration",), ("import_header", "import")),
    "c": (("struct_specifier", "union_specifier", "enum_specifier"), ("function_definition",), ("preproc_include",)),
    "cpp": (("class_specifier", "struct_specifier"), ("function_definition",), ("preproc_include",)),
    "csharp": (("class_declaration", "struct_declaration", "interface_declaration", "record_declaration",
                "enum_declaration"), ("method_declaration", "constructor_declaration"), ("using_directive",)),
    "ruby": (("class", "module"), ("method", "singleton_method"), ()),
    "php": (("class_declaration", "interface_declaration", "trait_declaration", "enum_declaration"),
            ("method_declaration", "function_definition"), ("namespace_use_declaration",)),
    "scala": (("class_definition", "object_definition", "trait_definition"), ("function_definition",),
              ("import_declaration",)),
}
GRAMMAR_LANGUAGES: tuple[str, ...] = tuple(DECLARATION_KINDS)


def grammar_availability() -> dict[str, str]:
    """``available`` or ``unavailable`` per DEV-320 language, from what really imports right now."""
    return {lang: ("available" if _parser_for(lang) is not None else "unavailable") for lang in GRAMMAR_LANGUAGES}


def _decl_name(lang: str, node: Any, src: bytes) -> str | None:
    if lang in ("c", "cpp") and node.type == "function_definition":
        scope, name = _cpp_function_name(node, src)
        return f"{scope.split('::')[-1]}.{name}" if scope and name else name
    ident = node.child_by_field_name("name")
    if ident is None and lang == "kotlin":
        ident = next((c for c in node.children if c.type in ("type_identifier", "simple_identifier", "identifier")), None)
    return _text(ident, src) if ident is not None else None


def _import_text(lang: str, node: Any, src: bytes) -> str:
    if lang in ("c", "cpp"):
        path = node.child_by_field_name("path")
        return _text(path, src).strip('<>"') if path is not None else _text(node, src)
    if lang == "go":
        path = node.child_by_field_name("path")
        return _text(path, src).strip('"`') if path is not None else _text(node, src)
    text = _text(node, src).strip().rstrip(";")
    for prefix in ("import ", "use ", "using "):
        if text.startswith(prefix):
            text = text[len(prefix):]
    return text.strip()


def parse_declarations(lang: str, content: str, rel_path: str, file_node_id: str):
    """Functions, classes and imports for a DEV-320 grammar language; None when the grammar is missing.

    Comments and strings are never walked as declarations, so they cannot create symbols.
    Ruby ``require``/``require_relative`` calls are recorded as imports.
    """
    if lang not in DECLARATION_KINDS:
        return None
    parser = _parser_for(lang)
    if parser is None:
        return None
    type_kinds, func_kinds, import_kinds = DECLARATION_KINDS[lang]
    src = content.encode("utf-8")
    root = parser.parse(src).root_node
    nodes: list[Node] = []
    edges: list[Edge] = []
    seen: set[str] = set()

    def add(node_id: str, name: str, ntype: NodeType, line: int, parent: str, etype: EdgeType, meta=None):
        if node_id in seen:
            return
        seen.add(node_id)
        nodes.append(Node(id=node_id, name=name, node_type=ntype, path=rel_path, start_line=line,
                          metadata={"backend": "tree_sitter", **(meta or {})}))
        edges.append(Edge(source_id=parent, target_id=node_id, edge_type=etype))

    def walk(node: Any, cls: str | None) -> None:
        t, line = node.type, node.start_point[0] + 1
        if t in ("comment", "line_comment", "block_comment", "string", "string_literal", "raw_string_literal"):
            return
        if t in import_kinds:
            target = _import_text(lang, node, src)
            add(f"import:{rel_path}:{target}", target, NodeType.IMPORT, line, file_node_id, EdgeType.IMPORTS)
            return
        if lang == "ruby" and t == "call":
            method = node.child_by_field_name("method")
            if method is not None and _text(method, src) in ("require", "require_relative"):
                args = node.child_by_field_name("arguments")
                target = _text(args, src).strip("()'\" ") if args is not None else ""
                if target:
                    add(f"import:{rel_path}:{target}", target, NodeType.IMPORT, line, file_node_id, EdgeType.IMPORTS)
                return
        if t in type_kinds:
            name = _decl_name(lang, node, src)
            has_body = lang not in ("c", "cpp") or node.child_by_field_name("body") is not None
            if name and has_body:
                add(f"class:{rel_path}:{name}", name, NodeType.CLASS, line,
                    f"class:{rel_path}:{cls}" if cls else file_node_id, EdgeType.CONTAINS)
                for child in node.children:
                    walk(child, name)
                return
        if t in func_kinds:
            name = _decl_name(lang, node, src)
            if name:
                qualified = f"{cls}.{name}" if cls and "." not in name else name
                add(f"func:{rel_path}:{qualified}", name.split(".")[-1], NodeType.FUNCTION, line,
                    f"class:{rel_path}:{cls}" if cls else file_node_id, EdgeType.CONTAINS,
                    {"class": cls} if cls else None)
            return
        for child in node.children:
            walk(child, cls)

    walk(root, None)
    return nodes, edges
