"""Direct proofs for workflow helpers: compliance, constitution, context evidence, debug/QA, deps, devtools (DEV-272)."""

import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from agtoosa.workflow import compliance, constitution, context_evidence, debug_qa, deps, devtools
from agtoosa.workflow.constitution import ConstitutionError
from agtoosa.workflow.debug_qa import DebugQAError
from agtoosa.workflow.deps import DepsError
from agtoosa.workflow.devtools import ToolError


def test_compliance_git_files_ignore_and_scan(tmp_path):
    assert compliance._git_files(tmp_path) is None
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "a.py"], check=True)
    assert compliance._git_files(tmp_path) == ["a.py"]

    assert compliance._ignored(tmp_path) == []
    ignore = tmp_path / compliance.IGNORE_FILE
    ignore.parent.mkdir(parents=True)
    ignore.write_text("# c\nskip_*.py\n\n", encoding="utf-8")
    assert compliance._ignored(tmp_path) == ["skip_*.py"]

    secret = 'aws = "AKIAABCDEFGHIJKLMNOP"\n'
    (tmp_path / "bad.py").write_text(secret, encoding="utf-8")
    (tmp_path / "skip_bad.py").write_text(secret, encoding="utf-8")
    (tmp_path / "ok.py").write_text(secret.strip() + "  # " + compliance.ALLOW_MARK + "\n", encoding="utf-8")
    (tmp_path / "pic.png").write_bytes(b"\x89PNG")
    findings = compliance.scan_secrets(tmp_path, ["bad.py", "skip_bad.py", "ok.py", "pic.png", "missing.py"])
    assert [f.path for f in findings] == ["bad.py"]


def test_constitution_artifacts_words_and_check_text(tmp_path):
    assert issubclass(ConstitutionError, ValueError)
    assert constitution._artifacts(tmp_path) == {}
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-001-a.md").write_text("# a", encoding="utf-8")
    (tmp_path / "docs" / "Master-Plan.md").write_text("# plan", encoding="utf-8")
    arts = constitution._artifacts(tmp_path)
    assert set(arts) == {"docs/specs/spec-DEV-001-a.md", "docs/Master-Plan.md"}
    assert set(constitution._artifacts(tmp_path, "DEV-001")) == {"docs/specs/spec-DEV-001-a.md"}

    assert constitution._words("Hello, World-1!") == "hello world 1"
    principles = [
        {"id": "P-1", "level": "error", "text": "no todo", "check": ("forbid", "TODO")},
        {"id": "P-2", "level": "warn", "text": "needs goal", "check": ("require-section", "Goal")},
        {"id": "P-3", "level": "warn", "text": "small", "check": ("max-tasks", "1")},
        {"id": "P-4", "level": "warn", "text": "req", "check": ("require", "MUST")},
        {"id": "P-5", "level": "warn", "text": "none", "check": None},
    ]
    text = "# S\nTODO\n- [ ] **Task 1.1**: a\n- [ ] **Task 1.2**: b\n"
    found = constitution.check_text(principles, "docs/specs/spec-DEV-001-a.md", text)
    assert {f.message.split(" ")[0] for f in found} == {"P-1", "P-2", "P-3", "P-4"}
    plain = constitution.check_text(principles, "docs/other.md", text)
    assert [f.message.split(" ")[0] for f in plain] == ["P-1"]


def test_context_evidence_tokens_load_and_render(tmp_path):
    assert context_evidence.tokens("") == 0
    assert context_evidence.tokens("abcd") == 1
    assert context_evidence.tokens("abcde") == 2

    path = tmp_path / "rubric.json"
    path.write_text(json.dumps({"tasks": [{"target": "x"}]}), encoding="utf-8")
    assert context_evidence.load_rubric(path) == [{"target": "x"}]
    path.write_text(json.dumps([{"target": "y"}]), encoding="utf-8")
    assert context_evidence.load_rubric(path) == [{"target": "y"}]
    path.write_text(json.dumps({"tasks": [{"no": 1}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        context_evidence.load_rubric(path)

    report = {"tasks": [{"target": "t", "pack_tokens": 3, "baseline_tokens": 9, "ratio": 0.333, "pack_recall": 1.0, "baseline_recall": 1.0}],
              "total_pack_tokens": 3, "total_baseline_tokens": 9, "mean_ratio": 0.333}
    table = context_evidence.render_rubric(report)
    assert "| t | 3 | 9 | 0.333 |" in table and "mean ratio 0.333" in table

    explain = {
        "target": "T", "pack_tokens": 5,
        "included": [{"node_type": "function", "name": "f", "citation": {"freshness": "stale", "path": "a.py", "start_line": 3, "revision": "abc", "reason": "why"}}],
        "excluded": [], "stale": [{"citation": {"path": "a.py", "freshness": "stale"}}],
        "coverage": {"unresolved_imports": {"count": 1}, "unresolved_calls": {"count": 2},
                     "unsupported_files": {"count": 0, "by_extension": {}}, "files_over_limit": {"count": 0, "limit_bytes": 2 * 1024 * 1024}},
    }
    rendered = context_evidence.render_explain(explain)
    assert "a.py:L3 @abc" in rendered and "nothing was cut" in rendered and "unresolved calls: 2" in rendered


def test_context_evidence_baseline_and_rubric_run(tmp_path):
    from agtoosa.graph.store import GraphStore

    (tmp_path / "m.py").write_text("def alpha_widget():\n    return 1\n", encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    store.set_fingerprint("m.py", "h", 1.0)
    base = context_evidence.plain_search_baseline(store, tmp_path, "alpha_widget lookup")
    assert base["files"] == ["m.py"] and base["tokens"] > 0
    assert context_evidence.plain_search_baseline(store, tmp_path, "zzzzzz")["files"] == []

    report = context_evidence.run_rubric(store, tmp_path, [{"target": "missing_symbol", "expect": ["m.py"]}])
    assert report["tasks"][0]["resolved"] is False
    assert report["mean_ratio"] is None or isinstance(report["mean_ratio"], float)


def test_debug_qa_session_helpers(tmp_path):
    assert issubclass(DebugQAError, ValueError)
    assert debug_qa._now().endswith("Z")
    with pytest.raises(DebugQAError):
        debug_qa._dbg_path(tmp_path, "Bad Slug")
    with pytest.raises(DebugQAError):
        debug_qa._load(tmp_path, "fresh")

    session = {"slug": "fresh", "mode": "quick", "problem": "boom", "repro": None, "regression_test": "",
               "instrumentation": ["log it"],
               "phases": [{"n": i + 1, "name": n, "done": i == 0, "notes": "ok" if i == 0 else ""} for i, n in enumerate(debug_qa.PHASES)]}
    debug_qa._save(tmp_path, session)
    assert debug_qa._load(tmp_path, "fresh")["problem"] == "boom"
    assert (tmp_path / ".agtoosa" / "debug" / "fresh.md").is_file()

    report = debug_qa.status(session)
    assert report["complete"] is False and "a recorded repro" in report["missing"]
    deep = dict(session, mode="deep", instrumentation=[])
    missing = debug_qa.status(deep)["missing"]
    assert "a regression test link" in missing and "instrumentation notes" in missing
    text = debug_qa.render(session)
    assert "Debug session: fresh" in text and "## Instrumentation" in text and "(none yet)" in text
    session["repro"] = {"command": "pytest", "exit_code": 1, "at": "now"}
    assert "`pytest` exit 1" in debug_qa.render(session)


def test_debug_qa_story_discovery(tmp_path):
    with pytest.raises(DebugQAError):
        debug_qa._qa_path(tmp_path, "nope")
    assert debug_qa._qa_path(tmp_path, "DEV-001").name == "DEV-001.json"
    assert debug_qa.discover_tests(tmp_path, "DEV-001") == {}
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_a.py").write_text("# DEV-001\ndef test_one():\n    '''AC-1'''\n\ndef helper():\n    'AC-2'\n", encoding="utf-8")
    (tests / "test_b.py").write_text("def broken(:\n# DEV-001\n", encoding="utf-8")
    (tests / "test_c.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    assert debug_qa.discover_tests(tmp_path, "DEV-001") == {"AC-1": ["tests/test_a.py::test_one"]}
    assert debug_qa._category([]) == "none"
    assert debug_qa._category(["tests/test_cli.py::t"]) == "integration"
    assert debug_qa._category(["tests/test_a.py::t"]) == "unit"


def test_deps_helpers(tmp_path):
    assert issubclass(DepsError, ValueError)
    assert deps.vkey("1.2.3") == (1, 2, 3)
    assert deps.vkey("2.0.0-rc1+build") == (2, 0, 0)
    assert deps.vkey("junk") == (0,)
    assert deps._load_cache(tmp_path) == {}
    cache = tmp_path / deps.CACHE
    cache.parent.mkdir(parents=True)
    cache.write_text('{"a": 1}', encoding="utf-8")
    assert deps._load_cache(tmp_path) == {"a": 1}

    class Resp:
        def __init__(self, payload):
            self.payload = payload

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps(self.payload).encode()

    with mock.patch("urllib.request.urlopen", return_value=Resp({"ok": 1})) as opened:
        assert deps._http("https://pypi.org/x", {"q": 1}) == {"ok": 1}
        assert opened.call_args[0][0].data == b'{"q": 1}'

    def fake(url, body=None):
        if "pypi.org" in url:
            return {"info": {"version": "9.9"}}
        if "registry.npmjs.org" in url:
            return {"version": "3.0"}
        return {"vulns": [{"id": "OSV-1", "summary": "bad"}]}

    with mock.patch.object(deps, "_http", side_effect=fake):
        assert deps.live_fetch("pypi", "pkg", "1.0") == {"latest": "9.9", "advisories": [{"id": "OSV-1", "summary": "bad"}]}
        assert deps.live_fetch("npm", "@s/pkg", None)["latest"] == "3.0"
        assert deps.live_fetch("go", "mod", None) == {"latest": None, "advisories": []}


def test_devtools_helpers(tmp_path):
    assert issubclass(ToolError, ValueError)
    assert devtools.usable_tool("definitely-not-a-real-tool-xyz") is None
    assert devtools.usable_tool("git")
    env = devtools.isolated_env({"PATH": "/bin", "AWS_SECRET_ACCESS_KEY": "x"}, tmp_path)
    assert env["HOME"] == str(tmp_path) and env["AGTOOSA_ISOLATED_HOME"] == "1"
    assert "AWS_SECRET_ACCESS_KEY" not in env

    assert devtools.map_modules(tmp_path) == []
    pkg = tmp_path / "agtoosa" / "sub"
    pkg.mkdir(parents=True)
    (pkg / "m.py").write_text("", encoding="utf-8")
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    assert devtools.map_modules(tmp_path) == ["agtoosa/sub/m.py"]
    assert devtools.map_entries(tmp_path) == {}
    mapfile = tmp_path / devtools.MAP_FILE
    mapfile.parent.mkdir(parents=True)
    mapfile.write_text("# map\n- `agtoosa/sub/m.py` — does things\n", encoding="utf-8")
    assert devtools.map_entries(tmp_path) == {"agtoosa/sub/m.py": "does things"}
