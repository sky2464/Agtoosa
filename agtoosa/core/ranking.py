"""One PageRank for every caller (DEV-286). Pure function: callers read the graph and pass ids and edges in."""

from typing import Dict, Iterable, List, Sequence, Tuple


def compute_link_ranks(
    node_ids: Sequence[str],
    links: Iterable[Tuple[str, str]],
    damping: float = 0.85,
    max_rounds: int = 100,
    tolerance: float = 1e-6,
) -> Dict[str, float]:
    """PageRank by power iteration; the scores sum to 1 and each round costs O(nodes + links).

    Repeated links count once and links to unknown nodes are ignored. The rank of nodes without outgoing links is
    spread evenly over all nodes.
    """
    ids = list(dict.fromkeys(node_ids))
    total = len(ids)
    if not total:
        return {}
    index = {nid: i for i, nid in enumerate(ids)}
    targets: List[List[int]] = [[] for _ in ids]
    for src, tgt in dict.fromkeys(links):
        if src in index and tgt in index:
            targets[index[src]].append(index[tgt])

    rank = [1.0 / total] * total
    for _ in range(max_rounds):
        dangling = sum(r for r, out in zip(rank, targets) if not out)
        fresh = [(1.0 - damping + damping * dangling) / total] * total
        for r, out in zip(rank, targets):
            if out:
                share = damping * r / len(out)
                for t in out:
                    fresh[t] += share
        change = sum(abs(a - b) for a, b in zip(fresh, rank))
        rank = fresh
        if change < tolerance:
            break
    return dict(zip(ids, rank))
