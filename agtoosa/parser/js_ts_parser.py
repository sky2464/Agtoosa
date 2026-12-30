"""Lightweight AST extractor for JavaScript and TypeScript files."""

import re
from pathlib import Path
from typing import List, Tuple

from agtoosa.core.model import Node, Edge, NodeType, EdgeType
from agtoosa.parser.base import BaseParser


class JavaScriptTypeScriptParser(BaseParser):
    """Extracts classes, functions, and import/export statements from JS/TS code."""

    # Imports: import { x } from 'y'; import type { x } from 'y'; import x from 'y'; const x = require('y')
    IMPORT_ESM_REGEX = re.compile(
        r"""import\s+(?:(?:(type)\s+)?(?:(?:\*\s+as\s+\w+|[\w$]+|{[^}]*})\s+from\s+)|)['"]([^'"]+)['"]""",
        re.MULTILINE
    )
    IMPORT_CJS_REGEX = re.compile(
        r"""(?:const|let|var)\s+(?:[\w$]+|{[^}]*})\s*=\s*require\(\s*['"]([^'"]+)['"]\s*\)""",
        re.MULTILINE
    )

    # Class definitions: class Foo extends Bar { ... }
    CLASS_REGEX = re.compile(
        r"""(?:export\s+)?(?:default\s+)?class\s+([a-zA-Z0-9_$]+)(?:\s+extends\s+([a-zA-Z0-9_$.]+))?\s*\{""",
        re.MULTILINE
    )

    # Function definitions:
    # 1. function foo(...) {
    # 2. const foo = (...) => { or const foo = function(...) {
    FUNC_DECL_REGEX = re.compile(
        r"""(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z0-9_$]+)\s*\(""",
        re.MULTILINE
    )
    ARROW_FUNC_REGEX = re.compile(
        r"""(?:export\s+)?(?:const|let|var)\s+([a-zA-Z0-9_$]+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[a-zA-Z0-9_$]+)\s*=>""",
        re.MULTILINE
    )

    def can_parse(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")

    def parse(self, file_path: Path, workspace_root: Path) -> Tuple[List[Node], List[Edge]]:
        nodes: List[Node] = []
        edges: List[Edge] = []

        rel_path = file_path.relative_to(workspace_root).as_posix()
        file_node_id = f"file:{rel_path}"

        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except (OSError, UnicodeDecodeError):
            return nodes, edges

        lines = content.splitlines()

        # File Node
        nodes.append(
            Node(
                id=file_node_id,
                name=file_path.name,
                node_type=NodeType.FILE,
                path=rel_path,
                metadata={"total_lines": len(lines), "language": "javascript_typescript"}
            )
        )

        from agtoosa.parser import grammar_adapters
        scan = grammar_adapters.scan_js_ts_module(content, rel_path, file_node_id, file_path.suffix.lower())
        if scan is not None:  # grammar path: imports, dynamic imports, calls and syntax errors from the tree
            nodes.extend(scan.nodes)
            edges.extend(scan.edges)
            if scan.syntax_error_lines:
                nodes[0].metadata["syntax_error_lines"] = scan.syntax_error_lines
            if scan.dynamic_imports:
                nodes[0].metadata["dynamic_import_lines"] = scan.dynamic_imports
            nodes[0].metadata["backend"] = "tree_sitter"
        regex_text = content if scan is None else ""

        # 1. Extract ESM Imports (regex fallback)
        for match in self.IMPORT_ESM_REGEX.finditer(regex_text):
            is_type = bool(match.group(1)) or match.group(0).startswith("import type")
            target_module = match.group(2)
            import_id = f"import:{rel_path}:{target_module}"
            line_idx = content[: match.start()].count("\n") + 1
            nodes.append(
                Node(
                    id=import_id,
                    name=target_module,
                    node_type=NodeType.IMPORT,
                    path=rel_path,
                    start_line=line_idx,
                    metadata={"is_type_only": is_type}
                )
            )
            edges.append(
                Edge(
                    source_id=file_node_id,
                    target_id=import_id,
                    edge_type=EdgeType.TYPE_DEPENDS_ON if is_type else EdgeType.IMPORTS,
                    metadata={"type_only": is_type}
                )
            )

        # 2. Extract CommonJS Imports
        for match in self.IMPORT_CJS_REGEX.finditer(regex_text):
            target_module = match.group(1)
            import_id = f"import:{rel_path}:{target_module}"
            line_idx = content[: match.start()].count("\n") + 1
            nodes.append(
                Node(
                    id=import_id,
                    name=target_module,
                    node_type=NodeType.IMPORT,
                    path=rel_path,
                    start_line=line_idx
                )
            )
            edges.append(
                Edge(
                    source_id=file_node_id,
                    target_id=import_id,
                    edge_type=EdgeType.IMPORTS
                )
            )

        # 3/4. Classes and functions: tree-sitter when the grammars are installed, else regex.
        from agtoosa.parser import grammar_adapters
        adapted = grammar_adapters.parse_js_ts_declarations(content, rel_path, file_node_id, file_path.suffix.lower())
        use_regex = adapted is None
        if adapted is not None:
            nodes.extend(adapted[0])
            edges.extend(adapted[1])

        # 3. Extract Classes (regex fallback)
        for match in self.CLASS_REGEX.finditer(content if use_regex else ""):
            class_name = match.group(1)
            extends_class = match.group(2)
            class_id = f"class:{rel_path}:{class_name}"
            line_idx = content[: match.start()].count("\n") + 1

            meta = {}
            if extends_class:
                meta["extends"] = extends_class

            nodes.append(
                Node(
                    id=class_id,
                    name=class_name,
                    node_type=NodeType.CLASS,
                    path=rel_path,
                    start_line=line_idx,
                    metadata=meta
                )
            )
            edges.append(
                Edge(
                    source_id=file_node_id,
                    target_id=class_id,
                    edge_type=EdgeType.CONTAINS
                )
            )

            if extends_class:
                edges.append(
                    Edge(
                        source_id=class_id,
                        target_id=f"type:{extends_class}",
                        edge_type=EdgeType.INHERITS,
                        provenance="inferred"
                    )
                )

        # 4. Extract Functions
        found_func_names = set()

        for match in self.FUNC_DECL_REGEX.finditer(content if use_regex else ""):
            func_name = match.group(1)
            if func_name in found_func_names:
                continue
            found_func_names.add(func_name)
            func_id = f"func:{rel_path}:{func_name}"
            line_idx = content[: match.start()].count("\n") + 1

            nodes.append(
                Node(
                    id=func_id,
                    name=func_name,
                    node_type=NodeType.FUNCTION,
                    path=rel_path,
                    start_line=line_idx
                )
            )
            edges.append(
                Edge(
                    source_id=file_node_id,
                    target_id=func_id,
                    edge_type=EdgeType.CONTAINS
                )
            )

        for match in self.ARROW_FUNC_REGEX.finditer(content if use_regex else ""):
            func_name = match.group(1)
            if func_name in found_func_names:
                continue
            found_func_names.add(func_name)
            func_id = f"func:{rel_path}:{func_name}"
            line_idx = content[: match.start()].count("\n") + 1

            nodes.append(
                Node(
                    id=func_id,
                    name=func_name,
                    node_type=NodeType.FUNCTION,
                    path=rel_path,
                    start_line=line_idx,
                    metadata={"style": "arrow"}
                )
            )
            edges.append(
                Edge(
                    source_id=file_node_id,
                    target_id=func_id,
                    edge_type=EdgeType.CONTAINS
                )
            )

        # Extract JS/TS Framework Semantics (Express routes, NestJS controllers & DI)
        from agtoosa.parser.frameworks import TypeScriptFrameworkExtractor
        fw_nodes, fw_edges = TypeScriptFrameworkExtractor.extract(content, rel_path, file_node_id)
        node_id_map = {n.id: n for n in nodes}
        for fwn in fw_nodes:
            if fwn.id in node_id_map:
                node_id_map[fwn.id].metadata.update(fwn.metadata)
            else:
                nodes.append(fwn)
                node_id_map[fwn.id] = fwn
        edges.extend(fw_edges)

        # Extract Event Lineage (Kafka, RabbitMQ, Redis, BullMQ, SQS)
        from agtoosa.parser.event_lineage import TypeScriptEventExtractor
        ev_nodes, ev_edges = TypeScriptEventExtractor.extract(content, rel_path, file_node_id)
        for evn in ev_nodes:
            if evn.id in node_id_map:
                node_id_map[evn.id].metadata.update(evn.metadata)
            else:
                nodes.append(evn)
                node_id_map[evn.id] = evn
        edges.extend(ev_edges)

        # DEV-320: Object.assign(X.prototype, A, B) records X mixes_in A, B.
        for m in re.finditer(r"Object\.assign\(\s*([A-Za-z_$][\w$]*)\.prototype\s*,([^)]*)\)", content):
            target_class = m.group(1)
            for mixin in m.group(2).split(","):
                mixin = mixin.strip()
                if re.fullmatch(r"[A-Za-z_$][\w$.]*", mixin):
                    edges.append(Edge(source_id=f"class:{rel_path}:{target_class}", target_id=f"type:{mixin}",
                                      edge_type=EdgeType.MIXES_IN, provenance="extracted"))
        return nodes, edges

