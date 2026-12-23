"""Universal Multi-Host Agent Skill & Token-Budgeted Topology Traversal (DEV-037).

Provides:
1. TopologyContextCompiler: PageRank-guided AST skeleton pruning under strict token budgets.
2. SkillInstaller: Automated generator and installer for Claude Code, Antigravity, and Cursor.
"""

from __future__ import annotations
from dataclasses import dataclass, field, asdict
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from agtoosa.core.context_selection import select_context
from agtoosa.core.ranking import compute_link_ranks
from agtoosa.core.submodular import estimate_token_cost
from agtoosa.graph.store import GraphStore
from agtoosa.graph.query import resolve_node


@dataclass
class BudgetedContextPack:
    """Bounded, token-pruned topology context pack for AI agents."""
    query: str
    budget_tokens: int
    tokens_used: int
    strategy: str
    nodes_included: int
    content: str
    certified_ratio: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class TopologyContextCompiler:
    """Compiles high-signal AST code skeletons prioritized by graph centrality under strict token limits."""

    def __init__(self, store: GraphStore):
        self.store = store

    def _estimate_tokens(self, text: str) -> int:
        """The shared token estimate, with a minimum of one."""
        return max(1, estimate_token_cost(text))

    def _compute_pagerank(self, damping: float = 0.85, max_iter: int = 100) -> Dict[str, float]:
        """PageRank over the whole graph, shared with the metrics engine (DEV-286)."""
        links = [(e["source_id"], e["target_id"]) for e in self.store.get_all_edges()]
        return compute_link_ranks([n["id"] for n in self.store.get_all_nodes()], links, damping, max_iter)

    def _render_skeleton(self, node: Dict[str, Any]) -> str:
        """Render a compact code skeleton for a symbol."""
        ntype = node.get("node_type", "")
        name = node.get("name", "")
        path = node.get("path", "")
        doc = node.get("docstring") or ""
        first_doc_line = doc.strip().split("\n")[0] if doc else ""

        if ntype == "class":
            return f"# {path}\nclass {name}:\n    \"\"\"{first_doc_line}\"\"\"\n    ...\n"
        elif ntype in ("function", "method"):
            return f"# {path}\ndef {name}(...):\n    \"\"\"{first_doc_line}\"\"\"\n    ...\n"
        else:
            return f"# {path} ({ntype}: {name})\n"

    def compile_budgeted_query(
        self,
        query: str,
        budget_tokens: int = 1500,
        strategy: str = "hybrid"
    ) -> BudgetedContextPack:
        """Compile context within budget using specified ranking strategy."""
        shown = query if len(query) <= 160 else query[:157] + "..."
        header = f"# 🧭 AgToosa Topology Context Pack for Query: '{shown}'\n# Strategy: {strategy} | Token Budget: {budget_tokens}\n\n"
        if estimate_token_cost(header) >= budget_tokens:
            header = ""
        report = self.select_nodes(query, budget_tokens - estimate_token_cost(header), self._render_part, strategy)
        content = header + "".join(self._render_part(n) for n in report["selected"])
        return BudgetedContextPack(
            query=query,
            budget_tokens=budget_tokens,
            tokens_used=estimate_token_cost(content),
            strategy=strategy,
            nodes_included=len(report["selected"]),
            content=content,
            certified_ratio=report["certified_ratio"],
        )

    def _render_part(self, node: Dict[str, Any]) -> str:
        return self._render_skeleton(node) + "\n"

    def select_nodes(self, query: str, budget_tokens: int, render: Callable[[Dict[str, Any]], str],
                     strategy: str = "hybrid", similar: Optional[Dict[str, float]] = None,
                     kinds: Optional[Sequence[str]] = None) -> Dict[str, Any]:
        """Read the graph and run the shared selection. ``pagerank`` and ``hybrid`` use centrality as a tie-breaker."""
        nodes = self.store.get_all_nodes()
        links = [(e["source_id"], e["target_id"]) for e in self.store.get_all_edges()]
        ranks = compute_link_ranks([n["id"] for n in nodes], links) if strategy in ("pagerank", "hybrid") else {}
        named = resolve_node(self.store, query) if len(query.split()) == 1 else None
        return select_context(query, nodes, links, ranks, budget_tokens, render,
                              named["id"] if named else None, similar, kinds)


class SkillInstaller:
    """Installs universal agent skills for Claude Code, Antigravity, and Cursor."""

    CLAUDE_SKILL_TEMPLATE = """---
name: agtoosa
description: Unified Graph-Native Engineering Operating System for codebase navigation, semantic search, and architecture verification.
---

# AgToosa Universal Agent Skill

Use this skill whenever you need to explore code symbols, trace dependencies, verify architecture drift, or generate living C4 architecture wikis.

## Available Commands & CLI Recipes:
- **Topology Search**: `agtoosa query "<question>" --budget 1500`
- **Living C4 Architecture Wiki**: `agtoosa wiki build`
- **Architecture Coupling Metrics**: `agtoosa wiki metrics`
- **Socratic Architecture Audit**: `agtoosa audit`
- **Visual-to-AST Drift Check**: `agtoosa graph drift visual`
- **Autonomous Cycle Decoupling**: `agtoosa refactor decouple`
- **Multimodal Diagram Ingestion**: `agtoosa ingest <path_or_url>`
"""

    CURSOR_RULE_TEMPLATE = """---
description: AgToosa Graph-Native Codebase Rule
globs: *
---

Always use AgToosa to query symbol topology and verify architectural invariants before modifying critical classes or core subsystems.
- Run `agtoosa query "<symbol>" --budget 1000` to inspect interface skeletons.
- Run `agtoosa audit` to review God nodes and dependency cycles.
"""

    OPENCODE_COMMAND_TEMPLATE = """---
description: "Use AgToosa's graph-native workflow to explore symbols, trace dependencies and verify architecture."
---

<!-- agtoosa-managed-command -->
# AgToosa Universal Agent Skill

Use this skill whenever you need to explore code symbols, trace dependencies, verify architecture drift, or generate living C4 architecture wikis.

## Available Commands & CLI Recipes:
- **Topology Search**: `agtoosa query "<question>" --budget 1500`
- **Living C4 Architecture Wiki**: `agtoosa wiki build`
- **Architecture Coupling Metrics**: `agtoosa wiki metrics`
- **Socratic Architecture Audit**: `agtoosa audit`
- **Visual-to-AST Drift Check**: `agtoosa graph drift visual`
- **Autonomous Cycle Decoupling**: `agtoosa refactor decouple`
- **Multimodal Diagram Ingestion**: `agtoosa ingest <path_or_url>`
"""

    def __init__(self, workspace_root: Optional[Path] = None):
        self.workspace_root = (workspace_root or Path.cwd()).resolve()

    def install(self, target: str = "all", custom_path: Optional[Path] = None) -> Dict[str, Any]:
        """Install skill bundles to specified agent hosts."""
        installed_files: List[str] = []
        installed_commands: List[str] = []

        if target in ("all", "claude"):
            claude_dir = self.workspace_root / ".claude" / "skills" / "agtoosa"
            claude_dir.mkdir(parents=True, exist_ok=True)
            skill_file = claude_dir / "SKILL.md"
            skill_file.write_text(self.CLAUDE_SKILL_TEMPLATE, encoding="utf-8")
            installed_files.append(str(skill_file))

        if target in ("all", "agents", "antigravity", "gemini"):
            agent_dir = self.workspace_root / ".agents" / "skills" / "agtoosa"
            agent_dir.mkdir(parents=True, exist_ok=True)
            skill_file = agent_dir / "SKILL.md"
            skill_file.write_text(self.CLAUDE_SKILL_TEMPLATE, encoding="utf-8")
            installed_files.append(str(skill_file))

        if target in ("all", "opencode"):
            opencode_dir = self.workspace_root / ".opencode" / "skills" / "agtoosa"
            opencode_dir.mkdir(parents=True, exist_ok=True)
            skill_file = opencode_dir / "SKILL.md"
            skill_file.write_text(self.CLAUDE_SKILL_TEMPLATE, encoding="utf-8")
            installed_files.append(str(skill_file))

            command_file = self.workspace_root / ".opencode" / "commands" / "agtoosa.md"
            command_file.parent.mkdir(parents=True, exist_ok=True)
            command_file.write_text(self.OPENCODE_COMMAND_TEMPLATE, encoding="utf-8")
            installed_commands.append(str(command_file))

        if target in ("all", "cursor"):
            cursor_dir = self.workspace_root / ".cursor" / "rules"
            cursor_dir.mkdir(parents=True, exist_ok=True)
            rule_file = cursor_dir / "agtoosa.mdc"
            rule_file.write_text(self.CURSOR_RULE_TEMPLATE, encoding="utf-8")
            installed_files.append(str(rule_file))

        if custom_path:
            custom_path.parent.mkdir(parents=True, exist_ok=True)
            custom_path.write_text(self.CLAUDE_SKILL_TEMPLATE, encoding="utf-8")
            installed_files.append(str(custom_path))

        return {
            "target": target,
            "installed_files": installed_files,
            "installed_commands": installed_commands,
        }
