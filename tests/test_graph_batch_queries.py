"""Bulk graph reads retain the semantics of individual lookups."""

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.caller_metrics import caller_names
from agtoosa.graph.store import GraphStore


def test_batch_equivalence(tmp_path):
    # DEV-374 AC-1
    store = GraphStore(tmp_path / "graph.db")
    store.insert_batch([
        Node("a", "run", NodeType.FUNCTION, "a.py", metadata={"tag": 42}),
        Node("b", "run", NodeType.FUNCTION, "b.py"),
        Node("c", "calc", NodeType.FUNCTION, "c.py"),
        Node("owner", "C", NodeType.CLASS, "c.py"),
    ], [
        Edge("a", "c", EdgeType.CALLS),
        Edge("a", "c", EdgeType.CALLS, provenance="inferred"),
        Edge("b", "c", EdgeType.CALLS),
        Edge("owner", "c", EdgeType.CONTAINS),
        Edge("c", "b", EdgeType.VERIFIES),
    ])
    ids = ["b", "a", "c", "a", "unknown"]
    paths = ["a.py", "b.py", "c.py", "missing"]
    deps = store.get_dependent_files_batch(paths)
    assert set(deps["c.py"]) == {"a.py", "b.py"}
    assert deps == {path: store.get_dependent_files(path) for path in paths}
    nodes = store.get_nodes_by_ids(iter(ids))
    assert nodes["a"]["metadata"] == {"tag": 42}
    assert "unknown" not in nodes
    for key in ids:
        assert nodes.get(key) == store.get_node(key)
    for direction in ("in", "out", "both", "invalid"):
        neighbors = store.get_neighbors_batch(ids, direction)
        assert neighbors == {key: store.get_neighbors(key, direction) for key in ids}
    neighbors = store.get_neighbors_batch(ids)["c"]
    assert [n["direction"] for n in neighbors] == ["out", "in", "in", "in", "in"]
    assert neighbors[2]["provenance"] == "inferred"
    assert neighbors[2]["metadata"] == {"tag": 42}
    with store._get_connection() as conn:
        names = store.caller_names_by_id(conn, ids)
        assert names == {key: caller_names(conn, key) for key in ids}
        assert names["c"] == ["run", "run"]
        assert names["b"] == []


def test_empty_and_chunked_lookups(tmp_path):
    # DEV-374 AC-1
    store = GraphStore(tmp_path / "graph.db")
    assert store.get_nodes_by_ids([]) == store.get_neighbors_batch([]) == {}
    assert store.get_dependent_files_batch([]) == {}
    ids = [str(i) for i in range(1001)]
    store.insert_batch([Node(k, k, NodeType.FUNCTION, k) for k in ids],
                       [Edge("0", "1000", EdgeType.CALLS)])
    assert set(store.get_nodes_by_ids(ids)) == set(ids)
    assert store.get_dependent_files_batch(ids)["1000"] == ["0"]
    assert store.get_neighbors_batch(ids)["1000"][0]["id"] == "0"
    with store._get_connection() as conn:
        queries = []
        conn.set_trace_callback(queries.append)
        assert store.caller_names_by_id(conn, []) == {}
        assert not queries
        assert store.caller_names_by_id(conn, ids)["1000"] == ["0"]
        assert 1 <= sum(q.lstrip().startswith("SELECT") for q in queries) <= 3


def test_caller_batches_share_snapshot_and_respect_existing_transaction(tmp_path):
    # DEV-374 AC-1
    store = GraphStore(tmp_path / "graph.db")
    ids = [str(i) for i in range(401)]
    store.insert_batch([Node("src", "before", NodeType.FUNCTION, "src.py")],
                       [Edge("src", key, EdgeType.CALLS) for key in ids])
    reads = []
    with store._get_connection() as reader, store._get_connection() as writer:
        def publish_between_chunks(sql):
            if sql.lstrip().startswith("SELECT"):
                reads.append(sql)
                if len(reads) == 2:
                    writer.execute("UPDATE nodes SET name = 'after'")
                    writer.commit()

        reader.set_trace_callback(publish_between_chunks)
        names = store.caller_names_by_id(reader, ids)
        assert names["0"] == names["400"] == ["before"]
        assert not reader.in_transaction
        assert store.caller_names_by_id(reader, ["0"]) == {"0": ["after"]}
        reader.execute("UPDATE nodes SET name = 'pending'")
        assert store.caller_names_by_id(reader, ["0"]) == {"0": ["pending"]}
        assert reader.in_transaction
        reader.rollback()
    assert store.get_node("src")["name"] == "after"
