"""Every context surface selects through the shared optimizer and stays inside its budget (DEV-286 AC-3, DEV-053 AC-4)."""

import json

import pytest

from agtoosa.cli.main import main
from agtoosa.core.context_compiler import ContextCompiler
from agtoosa.core.context_selection import score_nodes, select_context, split_terms
from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.core.submodular import SubmodularContextOptimizer, estimate_token_cost
from agtoosa.core.topology_compiler import TopologyContextCompiler
from agtoosa.graph.store import GraphStore
from agtoosa.mcp.server import MCPServer

BUDGETS = (500, 1500, 6000)


@pytest.fixture
def workspace(tmp_path):
    db = tmp_path / ".agtoosa" / "graph.db"
    db.parent.mkdir()
    store = GraphStore(db)
    nodes = [Node("story:DEV-900", "DEV-900", NodeType.STORY, "docs/specs/x.md", docstring="Invoice export for billing")]
    edges = []
    for i in range(12):
        nodes.append(Node(f"crit:{i}", f"AC-{i}", NodeType.CRITERION, "docs/specs/x.md", docstring=f"Invoice export case {i} " + "detail " * 30))
        nodes.append(Node(f"task:{i}", f"Task 1.{i}", NodeType.TASK, "docs/specs/x.md", docstring=f"Build billing step {i} " + "work " * 20,
                          metadata={"completed": i < 6}))
        edges += [Edge("story:DEV-900", f"crit:{i}", EdgeType.DEFINES), Edge("story:DEV-900", f"task:{i}", EdgeType.DEFINES)]
    nodes.append(Node("function:pkg/core.py:export_invoice", "export_invoice", NodeType.FUNCTION, "pkg/core.py", docstring="Export an invoice"))
    for i in range(150):
        nid = f"function:pkg/m{i}.py:billing_step_{i}"
        nodes.append(Node(nid, f"billing_step_{i}", NodeType.FUNCTION, f"pkg/m{i}.py", docstring="Invoice helper " + "words " * 15))
        edges.append(Edge(nid, "function:pkg/core.py:export_invoice", EdgeType.CALLS))
    store.insert_batch(nodes, edges)
    return tmp_path, store


@pytest.fixture
def optimizer_calls(monkeypatch):
    calls = []
    original = SubmodularContextOptimizer.optimize

    def spy(self, *args, **kwargs):
        calls.append(1)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(SubmodularContextOptimizer, "optimize", spy)
    return calls


@pytest.mark.parametrize("budget", BUDGETS)
@pytest.mark.parametrize("target", ["DEV-900", "export_invoice"])
@pytest.mark.parametrize("hybrid", [False, True])
def test_compiled_pack_is_within_budget(workspace, optimizer_calls, budget, target, hybrid):
    compiler = ContextCompiler(workspace[1])
    pack = compiler.compile_context(target, hybrid=hybrid, budget_tokens=budget)
    assert estimate_token_cost(pack) <= budget
    assert optimizer_calls and (compiler.last_excluded or budget == 6000)


@pytest.mark.parametrize("budget", BUDGETS)
def test_query_pack_is_within_budget(workspace, optimizer_calls, budget):
    pack = TopologyContextCompiler(workspace[1]).compile_budgeted_query("invoice billing " * 40, budget)
    assert estimate_token_cost(pack.content) == pack.tokens_used <= budget
    assert pack.nodes_included and optimizer_calls and 0 < pack.certified_ratio <= 1


@pytest.mark.parametrize("budget", BUDGETS)
def test_mcp_packs_are_within_budget(workspace, optimizer_calls, budget):
    root, store = workspace
    server = MCPServer(root)
    task = server.handle_tool_call("agtoosa_get_task_context", {"task_or_story": "DEV-900", "budget_tokens": budget})
    query = json.loads(server.handle_tool_call("agtoosa_budgeted_query", {"query": "invoice", "budget_tokens": budget}))
    pack = json.loads(server.handle_tool_call("agtoosa_submodular_context", {"target": "DEV-900", "budget_tokens": budget}))
    assert max(estimate_token_cost(t) for t in (task, query["content"], pack["prompt_pack"])) <= budget
    assert len(optimizer_calls) == 3


def test_cli_budget_option_reaches_the_pack(workspace, capsys):
    root, _ = workspace
    assert main(["-C", str(root), "context", "compile", "DEV-900", "--budget", "500"]) == 0
    assert estimate_token_cost(capsys.readouterr().out.rstrip("\n")) <= 500


def test_criteria_come_first_and_open_tasks_before_finished_ones(workspace):
    compiler = ContextCompiler(workspace[1])
    pack = compiler.compile_context("DEV-900", budget_tokens=1700)
    dropped = {e["name"] for e in compiler.last_excluded if "token budget" in e["reason"]}
    assert "AC-0" in pack and dropped
    kept_done = [i for i in range(6) if f"**Task 1.{i}**" in pack]
    kept_open = [i for i in range(6, 12) if f"**Task 1.{i}**" in pack]
    assert not kept_done or len(kept_open) == 6


def test_split_terms_reads_code_names():
    assert split_terms("GraphStore.insert_batch handles HTTPRequests") >= {"graph", "store", "insert", "batch", "http", "request"}
    assert "the" not in split_terms("the store")


def test_tests_and_docs_rank_below_the_code_they_describe():
    nodes = [{"id": i, "name": "export_invoice", "node_type": k, "path": p} for i, k, p in
             (("code", "function", "pkg/a.py"), ("test", "function", "tests/a.py"), ("doc", "doc", "docs/a.md"))]
    _, matches = score_nodes("export invoice", nodes, {})
    assert matches["code"]["invoice"] > matches["doc"]["invoice"] and matches["code"]["invoice"] > matches["test"]["invoice"]


def test_selection_covers_a_second_topic_before_repeating_the_first():
    nodes = [{"id": f"a{i}", "name": f"invoice_{c}", "node_type": "function", "path": "p.py"} for i, c in enumerate("xyz")]
    nodes.append({"id": "b", "name": "refund", "node_type": "function", "path": "q.py"})
    out = select_context("invoice refund", nodes, [], {}, 10, lambda n: "x" * 20)
    assert "b" in {n["id"] for n in out["selected"]} and len(out["selected"]) == 2
    assert len(out["ranked_out"]) == 2


def test_no_match_gives_an_empty_selection():
    out = select_context("zebra", [{"id": "a", "name": "invoice", "node_type": "function", "path": "p.py"}], [], {}, 100, lambda n: "x")
    assert out["selected"] == [] and out["ranked_out"] == []
