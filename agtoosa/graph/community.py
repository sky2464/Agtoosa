"""First-party deterministic community detection using modularity optimization (DEV-048).

Replaces the previous union-find connected-components fallback with a true modularity
optimizer so that minimal-dependency and optional-dependency installs answer the same
question (modularity clustering vs reachability).
"""

from collections import defaultdict
from typing import Dict, List, Set, Tuple, Any, Optional
import heapq
import math


def compute_modularity(
    adjacency: Dict[str, Set[str]],
    partition: List[Set[str]],
    total_edges: int
) -> float:
    """Compute Newman's modularity Q for a given partition of an undirected graph.

    Q = sum_c [ (e_c / m) - (a_c / (2m))^2 ]
    where:
      m = total edges
      e_c = number of edges within community c
      a_c = sum of degrees of nodes in community c
    """
    if total_edges <= 0 or not partition:
        return 0.0

    m2 = 2 * total_edges
    q = 0.0

    for community in partition:
        if not community:
            continue
        e_c = 0
        a_c = 0
        for u in community:
            neighbors = adjacency.get(u, set())
            a_c += len(neighbors)
            for v in neighbors:
                if v in community:
                    e_c += 1
        # Each internal edge was counted twice
        e_c = e_c // 2
        q += (e_c / total_edges) - ((a_c / m2) ** 2)

    return q


def detect_communities_modularity(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    node_map: Optional[Dict[str, Dict[str, Any]]] = None,
    prefer_networkx: bool = True
) -> Dict[str, Any]:
    """Detect communities using greedy modularity optimization.

    Guarantees consistent community detection semantics across all install profiles.
    Returns:
      {
        "is_available": bool,
        "algorithm": str,
        "modularity": float,
        "communities": List[Dict[str, Any]],
        "reason": Optional[str]
      }
    """
    if not node_map:
        node_map = {n["id"]: n for n in nodes}

    # Build undirected adjacency excluding self-loops
    adj: Dict[str, Set[str]] = defaultdict(set)
    valid_node_ids = set(node_map.keys())

    edge_set = set()
    for e in edges:
        src = e.get("source_id") or e.get("source")
        tgt = e.get("target_id") or e.get("target")
        if src in valid_node_ids and tgt in valid_node_ids and src != tgt:
            pair = tuple(sorted([src, tgt]))
            if pair not in edge_set:
                edge_set.add(pair)
                adj[src].add(tgt)
                adj[tgt].add(src)

    m = len(edge_set)
    n = len(valid_node_ids)

    if n < 3 or m < 2:
        return {
            "is_available": False,
            "algorithm": "none",
            "modularity": 0.0,
            "communities": [],
            "reason": "Graph too small or too sparse for modularity clustering (requires >= 3 nodes and >= 2 edges)"
        }

    # Try networkx greedy_modularity_communities if requested and available
    if prefer_networkx:
        try:
            import networkx as nx
            g = nx.Graph()
            for nid in valid_node_ids:
                g.add_node(nid)
            for u, v in edge_set:
                g.add_edge(u, v)

            nx_comms = list(nx.community.greedy_modularity_communities(g))
            if nx_comms:
                partition = leiden_refine(adj, [set(c) for c in nx_comms], m)
                q = compute_modularity(adj, partition, m)
                return _format_result(partition, q, "greedy_modularity_networkx", node_map)
        except Exception:
            pass

    # Pure-Python Clauset-Newman-Moore style greedy modularity optimizer
    # Start with each node in its own community
    # Greedily merge pair that maximizes Delta Q
    partition = _pure_python_greedy_modularity(valid_node_ids, adj, edge_set)
    partition = leiden_refine(adj, partition, m)
    q = compute_modularity(adj, partition, m)

    return _format_result(partition, q, "greedy_modularity_core", node_map)


def _pure_python_greedy_modularity(
    node_ids: Set[str],
    adj: Dict[str, Set[str]],
    edge_set: Set[Tuple[str, ...]]
) -> List[Set[str]]:
    """Greedy agglomerative modularity clustering in pure standard-library Python.

    Maintains deterministic execution by sorting node IDs and tie-breaking consistently.
    """
    m = len(edge_set)
    m2 = 2 * m

    # Initial state: each connected node is in its own community
    # Nodes with 0 edges are left in singleton communities
    active_nodes = [nid for nid in sorted(node_ids) if len(adj.get(nid, set())) > 0]
    isolated_nodes = [nid for nid in sorted(node_ids) if len(adj.get(nid, set())) == 0]

    # Map community_id -> set of member nodes
    comm_members: Dict[int, Set[str]] = {i: {nid} for i, nid in enumerate(active_nodes)}
    # Map node -> community_id
    node_comm: Dict[str, int] = {nid: i for i, nid in enumerate(active_nodes)}

    # Track degree sums a_i = degree of community i
    deg: Dict[int, int] = {i: len(adj[nid]) for i, nid in enumerate(active_nodes)}

    # Shared edge counts between neighbouring communities: shared[i][j] == shared[j][i] == w_ij
    shared: Dict[int, Dict[int, int]] = {i: {} for i in comm_members}
    for u, v in edge_set:
        c_u = node_comm[u]
        c_v = node_comm[v]
        if c_u != c_v:
            shared[c_u][c_v] = shared[c_u].get(c_v, 0) + 1
            shared[c_v][c_u] = shared[c_u][c_v]

    # Delta Q = 2 * (e_ij / m - (deg_i * deg_j) / (2 * m^2))
    def merge_gain(c1: int, c2: int) -> float:
        return (shared[c1][c2] / m) - ((deg[c1] * deg[c2]) / (2 * (m ** 2)))

    # Max-heap of candidate merges; equal gains resolve to the lowest (c1, c2) pair.
    # A queued gain may be out of date, but only ever too high: degrees only grow,
    # and every pair whose edge count grows is queued again. So an out-of-date
    # entry is simply re-scored when it surfaces.
    candidates: List[Tuple[float, int, int]] = []

    def queue_merge(c1: int, c2: int) -> None:
        gain = merge_gain(c1, c2)
        if gain > 0:
            heapq.heappush(candidates, (-gain, min(c1, c2), max(c1, c2)))

    for c1, neighbours in shared.items():
        for c2 in neighbours:
            if c1 < c2:
                queue_merge(c1, c2)

    # Agglomerate while positive Delta Q exists
    while candidates:
        negated, c_target, c_source = heapq.heappop(candidates)
        if c_target not in shared or c_source not in shared[c_target]:
            continue  # one side was already merged away
        if merge_gain(c_target, c_source) != -negated:
            queue_merge(c_target, c_source)
            continue

        # Merge c_source into c_target
        comm_members[c_target].update(comm_members.pop(c_source))
        deg[c_target] += deg.pop(c_source)

        for other, weight in shared.pop(c_source).items():
            del shared[other][c_source]
            if other == c_target:
                continue
            shared[c_target][other] = shared[c_target].get(other, 0) + weight
            shared[other][c_target] = shared[c_target][other]
            queue_merge(c_target, other)

    partition = list(comm_members.values())
    if isolated_nodes:
        # Group isolated nodes or keep as separate singletons
        for iso in isolated_nodes:
            partition.append({iso})

    return partition


def _connected_parts(members: Set[str], adj: Dict[str, Set[str]]) -> List[Set[str]]:
    """Split a node set into the connected components of its induced subgraph."""
    parts: List[Set[str]] = []
    unseen = set(members)
    for start in sorted(members):
        if start not in unseen:
            continue
        unseen.discard(start)
        part, stack = {start}, [start]
        while stack:
            for nb in sorted(adj.get(stack.pop(), ())):
                if nb in unseen:
                    unseen.discard(nb)
                    part.add(nb)
                    stack.append(nb)
        parts.append(part)
    return parts


def leiden_refine(
    adj: Dict[str, Set[str]],
    partition: List[Set[str]],
    total_edges: int,
    resolution: float = 1.0,
    max_rounds: int = 50,
) -> List[Set[str]]:
    """Leiden-style refinement of an existing partition (DEV-320).

    Repeats, to a fixed point: local moving (each node, in sorted order, joins the
    neighbouring community with the largest positive modularity gain), then
    refinement (every community is split into its connected parts), then
    aggregation (the refined parts become the next round's communities).

    Each move has a strictly positive gain and splitting a disconnected community
    never lowers Q (internal edges are unchanged; the squared degree term shrinks),
    so Q(after) >= Q(before) and every returned community is connected.
    Node order is sorted, so the result is deterministic.
    """
    m = total_edges
    if m <= 0 or not partition:
        return [set(c) for c in partition if c]
    m2 = 2.0 * m
    node_comm: Dict[str, int] = {}
    for idx, comm in enumerate(partition):
        for nid in comm:
            node_comm[nid] = idx
    for nid in adj:
        if nid not in node_comm:
            node_comm[nid] = len(partition) + len(node_comm)
    tot: Dict[int, float] = defaultdict(float)
    for nid, c in node_comm.items():
        tot[c] += len(adj.get(nid, ()))
    order = sorted(node_comm)

    for _ in range(max_rounds):
        moved = False
        # Local moving phase.
        for nid in order:
            k = float(len(adj.get(nid, ())))
            if k == 0:
                continue
            own = node_comm[nid]
            links: Dict[int, int] = defaultdict(int)
            for nb in adj[nid]:
                links[node_comm[nb]] += 1
            tot[own] -= k
            base = links.get(own, 0) - resolution * k * tot[own] / m2
            best, best_gain = own, 0.0
            for c in sorted(links):
                if c == own:
                    continue
                gain = links[c] - resolution * k * tot[c] / m2 - base
                if gain > best_gain + 1e-12:
                    best, best_gain = c, gain
            tot[best] += k
            if best != own:
                node_comm[nid] = best
                moved = True
        # Refinement + aggregation: connected parts become the new communities.
        groups: Dict[int, Set[str]] = defaultdict(set)
        for nid, c in node_comm.items():
            groups[c].add(nid)
        refined: List[Set[str]] = []
        for c in sorted(groups, key=lambda key: min(groups[key])):
            refined.extend(_connected_parts(groups[c], adj))
        split = len(refined) != len(groups)
        node_comm = {nid: idx for idx, part in enumerate(refined) for nid in part}
        tot = defaultdict(float)
        for nid, c in node_comm.items():
            tot[c] += len(adj.get(nid, ()))
        if not moved and not split:
            break
    groups = defaultdict(set)
    for nid, c in node_comm.items():
        groups[c].add(nid)
    return [groups[c] for c in sorted(groups, key=lambda key: min(groups[key]))]


def _format_result(
    partition: List[Set[str]],
    modularity: float,
    algorithm: str,
    node_map: Dict[str, Dict[str, Any]]
) -> Dict[str, Any]:
    """Format partition into standard community dictionaries."""
    results = []
    # Sort communities by size descending, then by lowest member ID for determinism
    sorted_partition = sorted(partition, key=lambda c: (-len(c), sorted(list(c))[0] if c else ""))

    for idx, comm in enumerate(sorted_partition, start=1):
        member_types = defaultdict(int)
        for nid in comm:
            ntype = node_map.get(nid, {}).get("node_type", "unknown")
            member_types[ntype] += 1

        sample = [node_map.get(nid, {}).get("name", nid) for nid in sorted(list(comm))[:5]]
        results.append({
            "community_id": idx,
            "size": len(comm),
            "node_types": dict(member_types),
            "members": sorted(list(comm)),
            "sample_members": sample
        })

    return {
        "is_available": True,
        "algorithm": algorithm,
        "modularity": round(modularity, 4),
        "communities": results,
        "refinement": "leiden",
        "reason": None
    }
