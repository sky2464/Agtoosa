"""Separate retrieval variants and held-out scoring (DEV-273 AC-2).

Variants are kept apart so each is measured on its own:
  lexical   SQLite FTS5 ranking
  hashed    zero-dependency feature-hashing vectors (not a learned model)
  semantic  optional learned provider; unavailable unless an embedder is supplied
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional

from agtoosa.graph.embeddings import HashedFeatureEmbeddingEngine
from agtoosa.graph.store import GraphStore

VARIANTS = ("lexical", "hashed", "semantic")
Embedder = Callable[[str], List[float]]


def retrieve_ids(store: GraphStore, variant: str, query: str, k: int = 5,
                 embedder: Optional[Embedder] = None) -> Optional[List[str]]:
    """Ranked node ids for one variant, or None when the variant is unavailable."""
    if variant == "lexical":
        return [h["id"] for h in store.query_fts(query, limit=k)]
    if variant == "hashed":
        return [r["node"]["id"] for r in HashedFeatureEmbeddingEngine().search(store, query, top_k=k)]
    if variant == "semantic":
        if embedder is None:
            return None
        qv = embedder(query)
        scored = []
        for n in store.get_all_nodes():
            text = " ".join(filter(None, [n.get("name"), n.get("docstring")]))
            nv = embedder(text)
            dot = sum(a * b for a, b in zip(qv, nv))
            norm = math.sqrt(sum(a * a for a in qv)) * math.sqrt(sum(b * b for b in nv))
            scored.append((dot / norm if norm else 0.0, n["id"]))
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [i for _, i in scored[:k]]
    raise ValueError(f"unknown retrieval variant: {variant}")


def evaluate_variants(store: GraphStore, questions: List[Dict[str, Any]], k: int = 5,
                      embedder: Optional[Embedder] = None) -> Dict[str, Any]:
    """Per-variant precision@k and recall over a held-out question set.

    Each question is {"question": str, "relevant": [node ids]}. An unavailable
    variant is reported as such, never scored as zero.
    """
    report: Dict[str, Any] = {"k": k, "questions": len(questions), "variants": {}}
    for variant in VARIANTS:
        p_sum = r_sum = 0.0
        scored = 0
        for q in questions:
            got = retrieve_ids(store, variant, q["question"], k, embedder)
            if got is None:
                break
            rel = set(q["relevant"])
            hit = len(rel & set(got))
            p_sum += hit / len(got) if got else 0.0
            r_sum += hit / len(rel) if rel else 0.0
            scored += 1
        if scored != len(questions) or not questions:
            report["variants"][variant] = {"status": "unavailable",
                                           "reason": "no learned embedder configured" if variant == "semantic" else "no questions"}
        else:
            report["variants"][variant] = {"status": "scored", "precision": round(p_sum / scored, 4),
                                           "recall": round(r_sum / scored, 4)}
    return report
