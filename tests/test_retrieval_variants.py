"""Held-out retrieval scoring per variant (DEV-273 AC-2)."""

import json
from pathlib import Path

from agtoosa.core.model import Node, NodeType
from agtoosa.graph.retrieval import evaluate_variants, retrieve_ids
from agtoosa.graph.store import GraphStore

FIX = Path(__file__).parent / "fixtures" / "retrieval_heldout" / "questions.json"


def _store(tmp_path):
    data = json.loads(FIX.read_text(encoding="utf-8"))
    store = GraphStore(tmp_path / "g.db")
    store.insert_batch([Node(id=n["id"], name=n["name"], node_type=NodeType(n["type"]), path=n["path"],
                             docstring=n["doc"]) for n in data["nodes"]], [])
    return store, data["questions"]


def test_variants_are_scored_separately_and_semantic_is_unavailable_offline(tmp_path):
    store, qs = _store(tmp_path)
    rep = evaluate_variants(store, qs, k=3)
    assert rep["variants"]["lexical"]["status"] == "scored"
    assert rep["variants"]["hashed"]["status"] == "scored"
    assert rep["variants"]["hashed"]["recall"] >= 0.6
    assert rep["variants"]["semantic"]["status"] == "unavailable"
    assert retrieve_ids(store, "semantic", "login", 3) is None


def test_optional_learned_provider_is_scored_when_supplied(tmp_path):
    store, qs = _store(tmp_path)

    def embed(text):  # tiny bag-of-letters stand-in for a learned model
        v = [0.0] * 26
        for ch in text.lower():
            if ch.isalpha():
                v[ord(ch) - 97] += 1
        return v

    rep = evaluate_variants(store, qs, k=3, embedder=embed)
    assert rep["variants"]["semantic"]["status"] == "scored"


def test_unknown_variant_rejected(tmp_path):
    store, _ = _store(tmp_path)
    try:
        retrieve_ids(store, "magic", "x")
    except ValueError:
        return
    raise AssertionError("expected ValueError")
