"""Shared context selection for every pack (DEV-286). Pure functions: callers read the graph and pass data in.

A query is split into terms. Each term is one thing the pack should cover, weighted by how rare it is in the graph.
`SubmodularContextOptimizer` then picks nodes, so a second node about a covered term is worth less than a first node
about an uncovered one.
"""

import math
import re
from collections import Counter, defaultdict
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from agtoosa.core.submodular import SubmodularContextOptimizer, estimate_token_cost

CODE_TYPES = ("function", "class", "method")
POOL = 200  # candidates handed to the optimizer, best first
LEAD_SHARE = 0.25  # part of the budget kept for the best matches, so many cheap nodes cannot crowd them out
TARGET = "__target__"
SIMILAR = "__similar__"
WORD = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
PIECE = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
COMMON = frozenset(
    "a an the and or of to in on at by for from with without into over is are be was it its this that these those as "
    "not no than then when where which who how what why do does did can could should must will would all any each every "
    "one two only also more most new add adds added use uses used make makes set sets get run py md".split())


def split_terms(text: str) -> Set[str]:
    """Lower-case words plus the parts of snake_case and camelCase names, with a plural s removed."""
    found: Set[str] = set()
    for word in WORD.findall(text or ""):
        parts = [p.lower() for p in PIECE.findall(word)]
        for t in [word.lower(), *parts]:
            t = t[:-1] if len(t) > 4 and t.endswith("s") and not t.endswith("ss") else t
            if len(t) > 1 and t not in COMMON:
                found.add(t)
    return found


def score_nodes(query: str, nodes: Sequence[Dict[str, Any]], ranks: Dict[str, float]) -> Tuple[Dict[str, float], Dict[str, Dict[str, float]]]:
    """Return term weights and, per node id, how strongly the node covers each term (0 to 1)."""
    wanted = split_terms(query)
    matches: Dict[str, Dict[str, float]] = {}
    seen: Counter = Counter()
    top = max(ranks.values(), default=0.0)
    for node in nodes:
        path = str(node.get("path") or "")
        in_name = wanted & split_terms(str(node.get("name") or ""))
        in_path = wanted & split_terms(path)
        in_doc = wanted & split_terms(str(node.get("docstring") or "")[:600])
        hit = in_name | in_path | in_doc
        if not hit:
            continue
        seen.update(hit)
        kind = 1.0 if node.get("node_type") in CODE_TYPES else 0.4
        if path.startswith("tests/") or "/tests/" in path:
            kind *= 0.4
        # Rank is a mild tie-breaker: a square root keeps one very central node from hiding the rest.
        prior = 0.75 + 0.25 * math.sqrt(ranks.get(node["id"], 0.0) / top) if top else 1.0
        matches[node["id"]] = {
            t: kind * prior * min(1.0, 0.6 * (t in in_name) + 0.4 * (t in in_path) + 0.3 * (t in in_doc)) for t in hit}
    weights = {t: math.log1p(len(nodes) / n) for t, n in seen.items()}
    return weights, matches


def select_context(
    query: str,
    nodes: Sequence[Dict[str, Any]],
    links: Iterable[Tuple[str, str]],
    ranks: Dict[str, float],
    budget_tokens: int,
    render: Callable[[Dict[str, Any]], str],
    target_id: Optional[str] = None,
    similar: Optional[Dict[str, float]] = None,
    kinds: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Pick the nodes for a pack whose rendered parts together fit ``budget_tokens``.

    ``target_id`` is the node the query names exactly, if any; it and its direct neighbours get their own weight.
    ``similar`` gives known closeness per node id (0 to 1), for example vector similarity. ``kinds`` limits node types.
    Returns the optimizer report plus ``ranked_out`` (candidates that were not selected, best first).
    """
    eligible = [n for n in nodes if n["id"] == target_id
                or (n.get("node_type") in kinds if kinds else n.get("node_type") not in ("import", "file"))]
    weights, matches = score_nodes(query, eligible, ranks)
    if target_id is not None:
        near: Dict[str, float] = defaultdict(float)
        near[target_id] = 4.0
        for src, tgt in links:
            if src == target_id or tgt == target_id:
                other = tgt if src == target_id else src
                near[other] = max(near[other], 0.3 + 0.7 * math.sqrt(ranks.get(other, 0.0) / max(max(ranks.values(), default=0.0), 1e-12)))
        weights[TARGET] = 2.0 * max(weights.values(), default=1.0)
        for nid, a in near.items():
            matches.setdefault(nid, {})[TARGET] = a

    if similar:
        weights[SIMILAR] = max(weights.values(), default=1.0)
        for nid, a in similar.items():
            if a > 0:
                matches.setdefault(nid, {})[SIMILAR] = min(1.0, a)

    by_id = {n["id"]: n for n in eligible}
    value = {nid: sum(weights[t] * math.log1p(a) for t, a in m.items()) for nid, m in matches.items() if nid in by_id}
    pool = [by_id[i] for i in sorted(value, key=lambda i: (-value[i], i))[:POOL]]
    seeds = [{"id": t, "weight": w} for t, w in sorted(weights.items())]
    same_place = {(s["id"], n["id"]): 0 for s in seeds for n in pool}
    optimizer = SubmodularContextOptimizer(
        seeds, pool, graph_distances=same_place, similarity_fn=lambda s, n: matches[n["id"]].get(s["id"], 0.0))
    costs = [estimate_token_cost(render(n)) for n in pool]
    lead, used = [], 0
    for i, cost in enumerate(costs):
        if used + cost > budget_tokens * LEAD_SHARE:
            break
        lead.append(i)
        used += cost
    report = optimizer.optimize(budget_tokens, costs, pinned=lead)
    chosen = {n["id"] for n in report["selected"]}
    report["ranked_out"] = [n for n in pool if n["id"] not in chosen]
    return report
