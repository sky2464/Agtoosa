"""AST extractor for Python source files using standard library ast."""

import ast
from pathlib import Path
from typing import List, Tuple, Optional

from agtoosa.core.model import Node, Edge, NodeType, EdgeType
from agtoosa.parser.base import BaseParser


class PythonASTParser(BaseParser):
    """Parses Python source files into AST symbols and relationship edges."""

    def can_parse(self, file_path: Path) -> bool:
        return file_path.suffix.lower() == ".py"

    def parse(self, file_path: Path, workspace_root: Path) -> Tuple[List[Node], List[Edge]]:
        nodes: List[Node] = []
        edges: List[Edge] = []

        rel_path = file_path.relative_to(workspace_root).as_posix()
        file_node_id = f"file:{rel_path}"

        try:
            source = file_path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source, filename=rel_path)
        except SyntaxError:
            # Create a file node indicating parse error
            nodes.append(
                Node(
                    id=file_node_id,
                    name=file_path.name,
                    node_type=NodeType.FILE,
                    path=rel_path,
                    metadata={"parse_warning": "syntax_error"}
                )
            )
            return nodes, edges

        # File Node
        module_doc = ast.get_docstring(tree)
        nodes.append(
            Node(
                id=file_node_id,
                name=file_path.name,
                node_type=NodeType.FILE,
                path=rel_path,
                docstring=module_doc,
                metadata={"total_lines": len(source.splitlines())}
            )
        )

        class Visitor(ast.NodeVisitor):
            def __init__(self):
                self.current_parent_id = file_node_id
                self.scope_prefix = rel_path.replace("/", ".").removesuffix(".py")
                self.in_type_checking = False
                self.function_depth = 0

            def visit_If(self, node: ast.If):
                is_type_checking = False
                if isinstance(node.test, ast.Name) and node.test.id == "TYPE_CHECKING":
                    is_type_checking = True
                elif isinstance(node.test, ast.Attribute) and node.test.attr == "TYPE_CHECKING":
                    is_type_checking = True

                prev = self.in_type_checking
                if is_type_checking:
                    self.in_type_checking = True
                self.generic_visit(node)
                self.in_type_checking = prev

            def visit_Import(self, node: ast.Import):
                for alias in node.names:
                    import_id = f"import:{rel_path}:{alias.name}"
                    nodes.append(
                        Node(
                            id=import_id,
                            name=alias.name,
                            node_type=NodeType.IMPORT,
                            path=rel_path,
                            start_line=node.lineno,
                            end_line=getattr(node, "end_lineno", node.lineno),
                            metadata={"asname": alias.asname, "type_checking": self.in_type_checking}
                        )
                    )
                    etype = EdgeType.TYPE_DEPENDS_ON if self.in_type_checking else EdgeType.IMPORTS
                    edges.append(
                        Edge(
                            source_id=file_node_id,
                            target_id=import_id,
                            edge_type=etype,
                            metadata={"type_checking": self.in_type_checking, "lazy": self.function_depth > 0}
                        )
                    )
                self.generic_visit(node)

            def visit_ImportFrom(self, node: ast.ImportFrom):
                mod = node.module or ""
                for alias in node.names:
                    full_name = f"{mod}.{alias.name}" if mod else alias.name
                    import_id = f"import:{rel_path}:{full_name}"
                    nodes.append(
                        Node(
                            id=import_id,
                            name=full_name,
                            node_type=NodeType.IMPORT,
                            path=rel_path,
                            start_line=node.lineno,
                            end_line=getattr(node, "end_lineno", node.lineno),
                            metadata={"module": mod, "name": alias.name, "asname": alias.asname, "level": node.level,
                                      "type_checking": self.in_type_checking}
                        )
                    )
                    etype = EdgeType.TYPE_DEPENDS_ON if self.in_type_checking else EdgeType.IMPORTS
                    edges.append(
                        Edge(
                            source_id=file_node_id,
                            target_id=import_id,
                            edge_type=etype,
                            metadata={"type_checking": self.in_type_checking, "lazy": self.function_depth > 0}
                        )
                    )
                self.generic_visit(node)

            def visit_ClassDef(self, node: ast.ClassDef):
                class_id = f"class:{rel_path}:{node.name}"
                doc = ast.get_docstring(node)
                bases = [ast.unparse(b) for b in node.bases if hasattr(ast, "unparse")]

                nodes.append(
                    Node(
                        id=class_id,
                        name=node.name,
                        node_type=NodeType.CLASS,
                        path=rel_path,
                        start_line=node.lineno,
                        end_line=getattr(node, "end_lineno", node.lineno),
                        docstring=doc,
                        metadata={"bases": bases}
                    )
                )
                edges.append(
                    Edge(
                        source_id=self.current_parent_id,
                        target_id=class_id,
                        edge_type=EdgeType.CONTAINS
                    )
                )

                # Record base inheritance
                for base in bases:
                    edges.append(
                        Edge(
                            source_id=class_id,
                            target_id=f"type:{base}",
                            edge_type=EdgeType.INHERITS,
                            provenance="inferred"
                        )
                    )
                    if base.split(".")[-1].endswith("Mixin") and len(bases) > 1:
                        edges.append(
                            Edge(
                                source_id=class_id,
                                target_id=f"type:{base}",
                                edge_type=EdgeType.MIXES_IN,
                                provenance="extracted"
                            )
                        )

                prev_parent = self.current_parent_id
                self.current_parent_id = class_id
                self.generic_visit(node)
                self.current_parent_id = prev_parent

            def visit_FunctionDef(self, node: ast.FunctionDef):
                self._handle_function(node)

            def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
                self._handle_function(node, is_async=True)

            def _handle_function(self, node, is_async=False):
                func_id = f"func:{rel_path}:{self.current_parent_id.split(':')[-1]}.{node.name}" if self.current_parent_id != file_node_id else f"func:{rel_path}:{node.name}"
                doc = ast.get_docstring(node)
                args = [a.arg for a in node.args.args]

                nodes.append(
                    Node(
                        id=func_id,
                        name=node.name,
                        node_type=NodeType.FUNCTION,
                        path=rel_path,
                        start_line=node.lineno,
                        end_line=getattr(node, "end_lineno", node.lineno),
                        docstring=doc,
                        metadata={"args": args, "is_async": is_async}
                    )
                )
                edges.append(
                    Edge(
                        source_id=self.current_parent_id,
                        target_id=func_id,
                        edge_type=EdgeType.CONTAINS
                    )
                )

                # Walk body to find function and method calls
                for child in ast.walk(node):
                    if isinstance(child, ast.Call):
                        if hasattr(child.func, "id"):
                            callee_name = child.func.id
                            edges.append(
                                Edge(
                                    source_id=func_id,
                                    target_id=f"func_call:{callee_name}",
                                    edge_type=EdgeType.CALLS,
                                    provenance="inferred"
                                )
                            )
                        elif isinstance(child.func, ast.Attribute):
                            callee_name = child.func.attr
                            receiver = ast.unparse(child.func.value) if hasattr(ast, "unparse") else ""
                            call_meta = {"receiver": receiver} if receiver else {}
                            # If calling self.method() or cls.method() inside a class, emit direct AST edge
                            if isinstance(child.func.value, ast.Name) and child.func.value.id in ("self", "cls"):
                                if self.current_parent_id and not self.current_parent_id.startswith("file:"):
                                    class_name = self.current_parent_id.split(":")[-1]
                                    target_method_id = f"func:{rel_path}:{class_name}.{callee_name}"
                                    edges.append(
                                        Edge(
                                            source_id=func_id,
                                            target_id=target_method_id,
                                            edge_type=EdgeType.CALLS,
                                            provenance="ast"
                                        )
                                    )
                            edges.append(
                                Edge(
                                    source_id=func_id,
                                    target_id=f"func_call:{callee_name}",
                                    edge_type=EdgeType.CALLS,
                                    provenance="inferred",
                                    metadata=call_meta
                                )
                            )

                prev_parent = self.current_parent_id
                self.current_parent_id = func_id
                self.function_depth += 1
                self.generic_visit(node)
                self.function_depth -= 1
                self.current_parent_id = prev_parent

        visitor = Visitor()
        visitor.visit(tree)

        # Extract Framework Semantics (FastAPI routes, Depends DI, SQLAlchemy/Django ORM)
        from agtoosa.parser.frameworks import PythonFrameworkExtractor
        fw_nodes, fw_edges = PythonFrameworkExtractor.extract(source, rel_path, tree, file_node_id)
        nodes.extend(fw_nodes)
        edges.extend(fw_edges)

        # Extract Event Lineage (Kafka, RabbitMQ, Redis, Celery)
        from agtoosa.parser.event_lineage import PythonEventExtractor
        ev_nodes, ev_edges = PythonEventExtractor.extract(tree, rel_path, file_node_id)
        nodes.extend(ev_nodes)
        edges.extend(ev_edges)

        return nodes, edges

