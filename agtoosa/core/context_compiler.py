"""Context Compiler v2: High-signal, token-efficient graph prompt packs for AI coding agents."""

from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
from agtoosa.core import citations as cit
from agtoosa.core import schema_check
from agtoosa.core.context_selection import select_context
from agtoosa.core.submodular import estimate_token_cost
from agtoosa.core.topology_compiler import TopologyContextCompiler
from agtoosa.graph.store import GraphStore
from agtoosa.graph.query import resolve_node, compute_impact

DEFAULT_PACK_BUDGET = 1500
NOT_PICKED = "not selected: adds less new coverage per token within the budget"


def rerank_by_feedback(candidates: List[str], feedback: List[Dict[str, Any]]) -> List[str]:
    """Re-rank packet file paths from run feedback (DEV-282); all data is passed in.

    Each feedback record lists ``read_after`` (files the agent read after the packet) and
    ``edited_outside`` (files it edited that the packet did not cite). A path's boost is how many
    records name it, and boosted paths the packet missed are appended so they can enter the top k.
    Ties keep the original packet order, so with no feedback the order is unchanged.
    """
    boost: Dict[str, int] = {}
    for record in feedback:
        for path in set(record.get("read_after", [])) | set(record.get("edited_outside", [])):
            boost[path] = boost.get(path, 0) + 1
    pool = list(dict.fromkeys(list(candidates) + sorted(boost)))
    order = {p: i for i, p in enumerate(pool)}
    return sorted(pool, key=lambda p: (-boost.get(p, 0), order[p]))


class ContextCompiler:
    """Extracts bounded subgraphs and renders clean Markdown context packs for LLMs."""

    def __init__(self, store: GraphStore, workspace_root: Optional[Path] = None):
        self.store = store
        self.root = workspace_root or cit.workspace_root_for(store.db_path)
        self._given_root = workspace_root  # None lets the memory bank find the root from the database path
        self._fingerprints: Dict[str, str] = {}
        # Structured record of the last compile, read by `context explain` (DEV-255).
        self.last_items: List[Dict[str, Any]] = []
        self.last_excluded: List[Dict[str, Any]] = []
        self.last_report: Dict[str, Any] = {}

    def _cite(self, node: Dict[str, Any], reason: str, score: Optional[float] = None) -> cit.Citation:
        c = cit.cite(self.root, node, reason, self._fingerprints, score)
        self.last_items.append({"id": node.get("id"), "name": node.get("name"), "node_type": node.get("node_type"),
                                "citation": c.to_dict()})
        return c

    def compile_context(self, target_id: str, radius: int = 2, hybrid: bool = False,
                        budget_tokens: int = DEFAULT_PACK_BUDGET) -> Optional[str]:
        """Compile a prompt pack of at most ``budget_tokens`` for a target task, story, or symbol.

        The record of what went in and out must match its contract, so a caller never writes a pack without one.
        """
        pack = self._compile_pack(target_id, radius, hybrid, budget_tokens)
        if pack is not None:
            schema_check.require_contract("context-compilation", {"target": target_id, "included": self.last_items,
                                                                  "excluded": self.last_excluded})
        return pack

    def _compile_pack(self, target_id: str, radius: int, hybrid: bool, budget_tokens: int) -> Optional[str]:
        self.last_items, self.last_excluded, self.last_report = [], [], {}
        self.snapshot_id = (self.store.get_latest_snapshot() or {}).get("id") or "unpublished"
        self._fingerprints = self.store.get_fingerprints()
        target_node = resolve_node(self.store, target_id)
        if not target_node:
            return None

        node_type = target_node["node_type"]
        
        # 1. Gather Story and Criteria
        story_node = None
        criteria: List[Dict[str, Any]] = []
        tasks: List[Dict[str, Any]] = []

        if node_type == "story":
            story_node = target_node
            neighbors = self.store.get_neighbors(story_node["id"], direction="out")
            for n in neighbors:
                if n["node_type"] == "criterion":
                    criteria.append(n)
                elif n["node_type"] == "task":
                    tasks.append(n)
        elif node_type == "task":
            # Find parent story
            in_neighbors = self.store.get_neighbors(target_node["id"], direction="in")
            for n in in_neighbors:
                if n["node_type"] == "story":
                    story_node = n
                    break
            if story_node:
                s_neighbors = self.store.get_neighbors(story_node["id"], direction="out")
                for n in s_neighbors:
                    if n["node_type"] == "criterion":
                        criteria.append(n)
            tasks.append(target_node)
        elif node_type in ("function", "class", "file"):
            # Symbol-focused context
            impact_res = compute_impact(self.store, target_node["id"], max_depth=radius)
            sem_related = None
            if hybrid:
                try:
                    from agtoosa.graph.query import hybrid_search
                    query_text = f"{target_node['name']} {target_node.get('docstring', '')}"
                    matches = hybrid_search(self.store, query_text, top_k=6)
                    sem_related = [m for m in matches if m["node"]["id"] != target_node["id"]]
                except Exception:
                    sem_related = None
            return self._render_symbol_pack(target_node, impact_res, sem_related, budget_tokens)

        # 2. Render: criteria and tasks first, then the code symbols that fit in what is left
        return self._render_lifecycle_pack(story_node or target_node, criteria, tasks, None, hybrid=hybrid,
                                           budget_tokens=budget_tokens)

    def _find_related_code_symbols(
        self,
        story: Optional[Dict[str, Any]],
        criteria: List[Dict[str, Any]],
        tasks: List[Dict[str, Any]],
        hybrid: bool = False,
        budget_tokens: int = 1500
    ) -> List[Dict[str, Any]]:
        text_corpus = ""
        if story:
            text_corpus += f"{story['name']} {story.get('docstring', '')} "
        for c in criteria:
            text_corpus += f"{c['name']} {c.get('docstring', '')} "
        for t in tasks:
            text_corpus += f"{t['name']} {t.get('docstring', '')} "

        if not text_corpus.strip():
            return []

        extra: Dict[str, Dict[str, Any]] = {}
        if hybrid:
            try:
                from agtoosa.graph.query import hybrid_search
                for m in hybrid_search(self.store, text_corpus, top_k=30):
                    extra[m["node"]["id"]] = {k: m.get(k) for k in ("rrf_score", "vector_score", "match_source")}
            except Exception:
                extra = {}  # embeddings are optional; term coverage still selects

        def annotated(node: Dict[str, Any]) -> Dict[str, Any]:
            return {**node, **extra.get(node["id"], {})}

        report = TopologyContextCompiler(self.store).select_nodes(
            text_corpus, budget_tokens, lambda n: self._symbol_entry(annotated(n))[0] + "\n",
            similar={i: m["vector_score"] or 0.0 for i, m in extra.items()}, kinds=("function", "class"))
        self.last_report = report
        self._note_excluded(report["ranked_out"][:20], NOT_PICKED)
        return [annotated(n) for n in report["selected"]]

    def _note_excluded(self, nodes: List[Dict[str, Any]], why: str) -> None:
        for n in nodes:
            self.last_excluded.append({"id": n.get("id"), "name": n.get("name"), "path": n.get("path"), "reason": why})

    def _symbol_entry(self, s: Dict[str, Any]) -> Tuple[str, str, Optional[float]]:
        """The rendered line for a code symbol, with the citation reason and score behind it."""
        line_info = f":L{s['start_line']}" if s.get("start_line") else ""
        doc = f"\n  > {s['docstring'][:120]}..." if s.get("docstring") else ""
        badge, reason, score = "", "covers terms of the story, criteria and tasks", None
        if s.get("vector_score") is not None:
            badge = f" [Cosine: {s['vector_score']:.3f}, Source: {s.get('match_source', 'hybrid')}]"
        if s.get("rrf_score") is not None:
            reason, score = f"hybrid match via {s.get('match_source', 'hybrid')}, rrf={s['rrf_score']:.4f}", s["rrf_score"]
        ref = cit.cite(self.root, s, reason, self._fingerprints, score).render()
        return f"- `{s['node_type'].upper()}` **{s['name']}** ({s['path']}{line_info}){badge} {ref}{doc}", reason, score

    def _keep_fitting(self, entries: List[Tuple[Dict[str, Any], str, str]], room: int) -> Tuple[List[str], int]:
        """Keep entries in order while they fit; cite what is kept and report what is not. Returns lines and room left."""
        kept: List[str] = []
        for node, line, reason in entries:
            cost = estimate_token_cost(line + "\n")
            if cost > room:
                self._note_excluded([node], "over the token budget")
                continue
            self._cite(node, reason)
            kept.append(line)
            room -= cost
        return kept, room

    def _selection_note(self) -> List[str]:
        if not self.last_report.get("selected_count"):
            return []
        return [f"> **Coverage:** ≥{int(self.last_report['certified_ratio'] * 100)}% of best score\n"]

    def _render_lifecycle_pack(
        self,
        root_node: Dict[str, Any],
        criteria: List[Dict[str, Any]],
        tasks: List[Dict[str, Any]],
        symbols: Optional[List[Dict[str, Any]]] = None,
        hybrid: bool = False,
        budget_tokens: int = DEFAULT_PACK_BUDGET
    ) -> str:
        """Render within budget. ``symbols=None`` selects them for the room left after criteria and tasks."""
        engine_label = " (Hybrid GraphRAG v2)" if hybrid else ""
        head = [f"# Agtoosa Context Pack{engine_label}: {root_node['name']}",
                f"> **Target ID:** `{root_node['id']}`",
                f"> **Source Spec:** `{root_node['path']}` {self._cite(root_node, 'requested target').render()}\n"]

        def invariants(rules: List[str]) -> List[str]:
            return ["## Architectural Invariants & Memory", *(f"- ⚠️ **Invariant:** {r}" for r in rules[:5]), ""] if rules else []

        def recall(files: Optional[List[str]]) -> List[str]:
            try:
                from agtoosa.review.memory import ArchitecturalMemory
                return ArchitecturalMemory(self.store, self._given_root).get_relevant_rules(root_node.get("name"), files)
            except Exception:
                return []

        # Which scoped rules apply is known only once code is chosen, so reserve room for the longest five.
        memory = invariants(sorted(recall(None), key=len, reverse=True))

        foot = ["## Instructions for AI Assistant",
                "1. Fulfill only the assigned tasks above while strictly obeying the Acceptance Criteria.",
                "2. Do not modify unlinked modules or alter unrelated public interfaces.",
                "3. Verify your implementation by running targeted tests before reporting completion."]
        titles = ["## Acceptance Criteria (EARS Requirements)", "## Assigned Tasks",
                  "## Direct Code Context (Hybrid Vector & Graph Retrieval)" if hybrid else "## Direct Code Context (Symbols & Locations)"]
        fixed = "\n".join(head + memory + foot + titles) + " " * 120  # the padding covers blank lines and the selection note
        room = max(0, budget_tokens - estimate_token_cost(fixed))
        for_code = room // 4 if symbols is None else 0

        def described(node: Dict[str, Any], sep: str) -> str:
            return f"{sep}{node['docstring']}" if node.get("docstring") else ""

        def entry(node: Dict[str, Any], prefix: str, sep: str, reason: str) -> Tuple[Dict[str, Any], str, str]:
            ref = cit.cite(self.root, node, reason, self._fingerprints).render()
            return node, f"- {prefix}**{node['name']}**{described(node, sep)} {ref}", reason

        crit_lines, left = self._keep_fitting(
            [entry(c, "", " — ", "acceptance criterion of the target story") for c in criteria], room - for_code)
        # Open tasks matter more than finished ones when both do not fit.
        ordered = sorted(tasks, key=lambda t: bool((t.get("metadata") or {}).get("completed")))
        task_lines, left = self._keep_fitting(
            [entry(t, "[✅ Completed] " if (t.get("metadata") or {}).get("completed") else "[🟨 Todo] ", ": ",
                   "task of the target story") for t in ordered], left)
        left += for_code
        if symbols is None:
            story = root_node if root_node.get("node_type") == "story" else None
            symbols = self._find_related_code_symbols(story, criteria, tasks, hybrid=hybrid, budget_tokens=left)
        code_lines: List[str] = []
        for s in symbols:
            line, reason, score = self._symbol_entry(s)
            self._cite(s, reason, score)
            code_lines.append(line)

        named = [t for n in criteria + tasks for t in re.findall(r"`([\w.\-]+(?:/[\w.\-]+)+)`", n.get("docstring") or "")]
        memory = invariants(recall([s["path"] for s in symbols if s.get("path")] + named))

        body = head + self._selection_note()
        for title, lines in zip(titles, (crit_lines, task_lines, code_lines)):
            if lines:
                body += [title, *lines, ""]
        return self._bounded("\n".join(body + memory + foot), budget_tokens)

    @staticmethod
    def _bounded(text: str, budget_tokens: int) -> str:
        """Last resort for budgets smaller than the fixed text of a pack."""
        return text if estimate_token_cost(text) <= budget_tokens else text[: max(0, budget_tokens) * 4]

    def _render_symbol_pack(
        self,
        target: Dict[str, Any],
        impact: Optional[Dict[str, Any]],
        sem_related: Optional[List[Dict[str, Any]]] = None,
        budget_tokens: int = DEFAULT_PACK_BUDGET
    ) -> str:
        head = [f"# Symbol Context Pack: {target['name']}",
                f"> **Type:** `{target['node_type'].upper()}` | **Location:** `{target['path']}` {self._cite(target, 'requested target').render()}"]
        if target.get("docstring"):
            head.append(f"> **Docstring:** {target['docstring'][: max(200, budget_tokens)]}\n")

        impacted = (impact or {}).get("impacted") or []
        related_title = "## Semantically Related Symbols (Hybrid GraphRAG)"
        impact_title = [f"## Blast Radius ({(impact or {}).get('impacted_count', 0)} upstream callers/dependents)",
                        "Be careful not to break the following dependents when refactoring:"]
        lines: Dict[str, Tuple[str, str, Optional[float]]] = {}
        nodes: Dict[str, Dict[str, Any]] = {}
        closeness: Dict[str, float] = {}
        for item in sem_related or []:
            node, score, source = item["node"], item.get("vector_score", 0.0), item.get("match_source", "hybrid")
            reason = "semantically related, similarity %.3f" % score
            ref = cit.cite(self.root, node, reason, self._fingerprints, score).render()
            nodes[node["id"]], closeness[node["id"]] = node, score
            lines[node["id"]] = (f"- `{node['node_type'].upper()}` **{node['name']}** ({node['path']}) "
                                 f"[Similarity: {score:.3f} | {source}] {ref}", reason, score)
        related_ids = set(lines)
        for imp in impacted:
            reason = "blast radius, hop %s via %s" % (imp["depth"], imp["relationship"])
            ref = cit.cite(self.root, imp, reason, self._fingerprints).render()
            nodes[imp["id"]], closeness[imp["id"]] = imp, 1.0 / max(1, imp["depth"])
            lines[imp["id"]] = (f"- [Hop {imp['depth']}] `{imp['node_type'].upper()}` **{imp['name']}** ({imp['path']}) "
                                f"via {imp['relationship']} {ref}", reason, None)
            related_ids.discard(imp["id"])

        room = budget_tokens - estimate_token_cost("\n".join([*head, related_title, *impact_title]) + " " * 120)
        self.last_report = select_context(
            f"{target['name']} {target.get('docstring') or ''}", list(nodes.values()), [], {}, room,
            lambda n: lines[n["id"]][0] + "\n", similar=closeness, kinds=sorted({n["node_type"] for n in nodes.values()}))
        self._note_excluded(self.last_report["ranked_out"][:20], NOT_PICKED)
        related, dependents = [], []
        for node in self.last_report["selected"]:
            line, reason, score = lines[node["id"]]
            self._cite(node, reason, score)
            (related if node["id"] in related_ids else dependents).append(line)

        body = head + self._selection_note()
        if related:
            body += [related_title, *related, ""]
        if dependents:
            body += [*impact_title, *dependents, ""]
        return self._bounded("\n".join(body), budget_tokens)
