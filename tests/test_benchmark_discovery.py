import argparse
import json
import subprocess

from agtoosa.cli.lifecycle_cmd import cmd_ci_benchmark
from agtoosa.core.model import Node, NodeType
from agtoosa.graph.store import GraphStore


def init_repo(root, source):
    lib = root / "agtoosa/lib.py"
    lib.parent.mkdir()
    lib.write_text(source, encoding="utf-8")
    for command in (["init", "-q"], ["add", "agtoosa"], ["commit", "-qm", "base"]):
        subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com",
                        "-c", "core.hooksPath=/dev/null", *command], cwd=root, check=True)
    store = GraphStore(root / ".agtoosa/graph.db")
    store.insert_batch([Node(id=f"function:agtoosa/lib.py:{name}", name=name,
                             node_type=NodeType.FUNCTION, path="agtoosa/lib.py",
                             start_line=i, end_line=i)
                        for i, name in enumerate(("work", "fresh", "needs"), 1)], [])
    return lib


def check(root, capsys, base="HEAD", threshold=10):
    args = argparse.Namespace(base=base, strict=True, json=True, threshold=threshold)
    code = cmd_ci_benchmark(args, root)
    return code, json.loads(capsys.readouterr().out)


def test_no_unrelated_fallback(tmp_path, capsys):
    # DEV-367 AC-1
    init_repo(tmp_path, "def work(): return 1\n")
    (tmp_path / "README.md").write_text("notes")
    for base, expected, verdict in (("missing", 1, "INCONCLUSIVE"), ("HEAD", 0, "NOT_APPLICABLE")):
        code, report = check(tmp_path, capsys, base)
        assert (code, report["verdict"], report["total_benchmarked"]) == (expected, verdict, 0)
    (tmp_path / "agtoosa/unknown.py").write_text("x = 1")
    code, report = check(tmp_path, capsys)
    assert (code, report["verdict"], report["total_benchmarked"]) == (1, "INCONCLUSIVE", 0)
