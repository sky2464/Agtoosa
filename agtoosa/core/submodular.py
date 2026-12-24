"""Submodular context optimization for AI coding agents (DEV-053, certificate added by DEV-286).

Chooses a context pack S from candidates V:
    maximize f(S)  subject to  sum_{v in S} c(v) <= B

- B is the token budget and c(v) the token cost of candidate v.
- f(S) = sum_u w_u * log(1 + sum_{v in S} a(u, v)) with a(u, v) >= 0, which is monotone and submodular.

Selection is lazy greedy by gain per token, compared with the best single item. No fixed approximation ratio is
claimed for it. Instead every result carries a bound computed for that result: for any set S,
    f(best) <= f(S) + U(S)
where U(S) fills the whole budget B fractionally with the highest remaining gains per token. The certified ratio is
f(selected) divided by the smallest such bound seen. It speaks about f only, not about how useful the pack is.
"""

import heapq
import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple


def estimate_token_cost(text: str) -> int:
    """The one token estimate used for budgets: about 4 characters per token, rounded up."""
    return math.ceil(len(text) / 4)


class SubmodularContextOptimizer:
    """Selects a context subset under a token budget and certifies how close to optimal it is."""

    def __init__(
        self,
        seeds: List[Dict[str, Any]],
        candidates: List[Dict[str, Any]],
        graph_distances: Optional[Dict[Tuple[str, str], int]] = None,
        similarity_fn: Optional[Callable[[Dict[str, Any], Dict[str, Any]], float]] = None
    ):
        self.seeds = seeds
        self.candidates = candidates
        self.graph_dist = graph_distances or {}
        self.sim_fn = similarity_fn or self._default_similarity

    def _default_similarity(self, node_a: Dict[str, Any], node_b: Dict[str, Any]) -> float:
        """Token Jaccard similarity between two nodes' names and docstrings."""
        text_a = f"{node_a.get('name', '')} {node_a.get('docstring', '')}".lower()
        text_b = f"{node_b.get('name', '')} {node_b.get('docstring', '')}".lower()
        set_a = set(text_a.split())
        set_b = set(text_b.split())
        if not set_a or not set_b:
            return 0.05
        inter = len(set_a & set_b)
        union = len(set_a | set_b)
        return max(0.05, inter / union if union > 0 else 0.05)

    def _affinity(self, seed: Dict[str, Any], cand: Dict[str, Any]) -> float:
        """a(u, v): similarity decayed by graph distance (3 hops assumed when unknown), never negative."""
        u, v = seed["id"], cand["id"]
        dist = self.graph_dist.get((u, v), self.graph_dist.get((v, u), 3))
        return max(0.0, self.sim_fn(seed, cand)) * math.exp(-0.5 * dist)

    def evaluate_coverage(self, selected_indices: Set[int]) -> float:
        """Evaluate f(S) directly from its definition."""
        return sum(
            float(seed.get("weight", 1.0)) * math.log1p(sum(self._affinity(seed, self.candidates[i]) for i in selected_indices))
            for seed in self.seeds
        )

    def optimize(self, budget_tokens: int, costs: Optional[Sequence[int]] = None,
                 pinned: Sequence[int] = ()) -> Dict[str, Any]:
        """Select within budget. Pass ``costs`` when the rendered size differs from the candidate's own text.

        ``pinned`` candidates are taken first, in order, when they fit; the certified ratio still covers the whole pack.
        """
        if costs is None:
            costs = [estimate_token_cost(c.get("content") or c.get("docstring") or c.get("name") or "") for c in self.candidates]
        costs = [max(1, int(c)) for c in costs]
        weights = [float(s.get("weight", 1.0)) for s in self.seeds]
        # An item that cannot fit alone is in no feasible pack, so it is left out of the bound too.
        table: Dict[int, List[Tuple[int, float]]] = {}
        for i, cand in enumerate(self.candidates):
            if costs[i] <= budget_tokens:
                row = ((k, self._affinity(seed, cand)) for k, seed in enumerate(self.seeds))
                table[i] = [(k, a) for k, a in row if a > 0]
        covered = [0.0] * len(self.seeds)

        def gain_of(i: int) -> float:
            return sum(weights[k] * math.log1p(a / (1.0 + covered[k])) for k, a in table[i])

        def headroom(skip: Set[int]) -> float:
            """U(S): the budget filled fractionally with the best remaining gains per token."""
            gains = sorted(((gain_of(i), costs[i]) for i in table if i not in skip), key=lambda g: g[0] / g[1], reverse=True)
            room, extra = budget_tokens, 0.0
            for g, c in gains:
                if c >= room:
                    return extra + g * room / c
                extra += g
                room -= c
            return extra

        picked: List[int] = []
        spent, score = 0, 0.0
        first = {i: gain_of(i) for i in table}
        bound = headroom(set())
        for i in dict.fromkeys(pinned):
            if i in table and spent + costs[i] <= budget_tokens:
                score += gain_of(i)
                picked.append(i)
                spent += costs[i]
                for k, a in table[i]:
                    covered[k] += a
        heap = [(-g / costs[i], i) for i, g in first.items() if i not in picked]
        heapq.heapify(heap)
        checkpoint = len(picked) + 1
        while heap:
            _, i = heapq.heappop(heap)
            if spent + costs[i] > budget_tokens:
                continue  # the room left only shrinks, so this item can never fit again
            gain = gain_of(i)
            if gain <= 1e-9:
                continue
            key = -gain / costs[i]
            if heap and key > heap[0][0]:
                heapq.heappush(heap, (key, i))  # its gain went down since it was queued
                continue
            picked.append(i)
            spent += costs[i]
            score += gain
            for k, a in table[i]:
                covered[k] += a
            if len(picked) == checkpoint:
                bound = min(bound, score + headroom(set(picked)))
                checkpoint *= 2
        bound = min(bound, score + headroom(set(picked)))

        if first:
            single = max(first, key=lambda i: first[i])
            if first[single] > score:
                picked, spent, score = [single], costs[single], first[single]

        ratio = min(1.0, score / bound) if bound > 0 else 1.0
        return {
            "selected": [self.candidates[i] for i in picked],
            "tokens_used": spent,
            "budget_tokens": budget_tokens,
            "coverage_score": round(score, 4),
            "certified_ratio": math.floor(ratio * 1000) / 1000,  # rounded down so it never overstates
            "selected_count": len(picked),
            "candidate_count": len(self.candidates),
        }
