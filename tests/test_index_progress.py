"""DEV-347: a long graph build shows that it works, how far it is, and when it is done."""

import io
import json
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from agtoosa.cli import graph_cmd
from agtoosa.cli import progress as pg
from agtoosa.cli.progress import IndexProgress
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine

REPO = Path(__file__).resolve().parents[1]


class Screen(io.StringIO):
    def isatty(self):
        return True


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def ws(tmp_path):
    (tmp_path / "a.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("from a import helper\n\ndef caller():\n    return helper()\n", encoding="utf-8")
    return tmp_path


def _still(monkeypatch):
    """No timer thread: the test calls refresh() itself."""
    monkeypatch.setattr(pg.threading.Thread, "start", lambda self: None)
    monkeypatch.setattr(pg.threading.Thread, "join", lambda self: None)


def test_indexer_reports_every_step_in_order(ws):
    """DEV-347 AC-1"""
    seen = []
    ParserEngine().index_workspace(ws, GraphStore(ws / "g.db"), progress=lambda *a: seen.append(a))
    steps = list(dict.fromkeys(s[0] for s in seen))
    assert steps == [key for key, _label in pg.STEPS]
    assert ("scan", 2, 0, None) in seen
    shares = [s[3] for s in seen if s[0] == "parse"]
    assert shares[0] == 0 and shares == sorted(shares) and shares[-1] < 1
    assert any(s[0] == "link" and s[2] >= 1 for s in seen)


def test_progress_does_not_change_the_graph(ws):
    """DEV-347 AC-1"""
    plain, shown = GraphStore(ws / "p.db"), GraphStore(ws / "s.db")
    ParserEngine().index_workspace(ws, plain)
    ParserEngine().index_workspace(ws, shown, progress=lambda *a: None)
    assert plain.get_all_nodes() == shown.get_all_nodes()

    def key(e):
        return (e["source_id"], e["target_id"], e["edge_type"], e["provenance"])
    assert sorted(map(key, plain.get_all_edges())) == sorted(map(key, shown.get_all_edges()))


def test_terminal_line_is_redrawn_and_cleared(monkeypatch):
    """DEV-347 AC-1"""
    _still(monkeypatch)
    monkeypatch.setenv("TERM", "xterm")
    monkeypatch.setattr(pg.shutil, "get_terminal_size", lambda *_a: SimpleNamespace(columns=80))
    screen, clock = Screen(), Clock()
    with IndexProgress(screen, clock) as shown:
        shown.report("parse", 0, 1000, 0.0)
        clock.now = 60
        shown.report("parse", 700, 1000, 0.5)
        shown.refresh()
        line = screen.getvalue().split("\r")[-1]
        assert line.startswith("[3/6] Reading files [#####-----] 50%  1m 00s, about 1m 00s left in step")
        assert len(line) < 80
        shown.report("save")
        shown.refresh()
        assert screen.getvalue().split("\r")[-1].startswith("[4/6] Saving  1m 00s")
    assert "\n" not in screen.getvalue()
    assert screen.getvalue().endswith(" \r")


def test_elapsed_time_moves_while_a_step_reports_nothing(monkeypatch):
    """DEV-347 AC-1: saving has nothing to count, so a timer keeps the line alive."""
    monkeypatch.setenv("TERM", "xterm")
    monkeypatch.setattr(pg, "DRAW_EVERY", 0.01)
    drawn = threading.Event()

    class Counting(Screen):
        count = 0

        def write(self, text):
            Counting.count += 1
            if Counting.count >= 3:
                drawn.set()
            return super().write(text)

    with IndexProgress(Counting()) as shown:
        shown.report("save")
        assert drawn.wait(5)


@pytest.mark.parametrize("share, seconds, left", [
    (None, 60, None), (0.05, 60, None), (0.5, 1, None), (1.0, 60, None), (0.25, 30, 90), (0.5, 10, 10),
])
def test_estimate_needs_a_measured_pace(share, seconds, left):
    """DEV-347 AC-2"""
    assert pg.seconds_left(share, seconds) == left


def test_estimate_starts_over_with_each_step(monkeypatch):
    """DEV-347 AC-2"""
    _still(monkeypatch)
    clock = Clock()
    shown = IndexProgress(io.StringIO(), clock)
    shown.report("parse", 1, 2, 0.5)
    clock.now = 100
    shown.report("link", 1, 2)
    assert "left" not in shown.plain_line()
    clock.now = 110
    shown.report("link", 1, 2)
    assert "about 10s left in step" in shown.plain_line()


def test_without_a_terminal_only_long_runs_add_lines(monkeypatch):
    """DEV-347 AC-3"""
    _still(monkeypatch)
    out, clock = io.StringIO(), Clock()
    with IndexProgress(out, clock) as shown:
        shown.report("parse", 0, 100, 0.0)
        for second in range(0, 26):
            clock.now = second
            shown.report("parse", second, 100, second / 100)
            shown.refresh()
    lines = out.getvalue().splitlines()
    assert len(lines) == 2
    assert lines[0].strip() == "step 3 of 6: Reading files, 10 of 100 files, running for 10s, about 1m 30s left in step"
    assert "\r" not in out.getvalue()


def test_dumb_terminal_gets_plain_lines(monkeypatch):
    """DEV-347 AC-3"""
    monkeypatch.setenv("TERM", "dumb")
    assert not IndexProgress(Screen()).live


def test_short_run_in_a_pipe_prints_only_the_result(ws):
    """DEV-347 AC-3, AC-4"""
    run = subprocess.run([sys.executable, "-m", "agtoosa", "-C", str(ws), "graph", "build"],
                         cwd=REPO, capture_output=True, text=True, encoding="utf-8", env=None)
    assert run.returncode == 0, run.stderr
    assert run.stderr == ""
    assert "Indexing complete in " in run.stdout


def test_onboard_json_stays_json(ws, monkeypatch, capsys):
    """DEV-347 AC-3"""
    from agtoosa.cli import main as cli_main
    monkeypatch.setattr(pg, "PLAIN_EVERY", 0.0)
    monkeypatch.setattr(sys, "argv", ["agtoosa", "-C", str(ws), "onboard", "--json", "--no-git-hooks"])
    assert cli_main.main() in (0, None)
    captured = capsys.readouterr()
    assert captured.err == "" and json.loads(captured.out)["graph"]["built"]


def test_onboard_shows_progress(ws, monkeypatch, capsys):
    """DEV-347 AC-1"""
    from agtoosa.cli import main as cli_main
    monkeypatch.setattr(pg, "PLAIN_EVERY", 0.0)
    monkeypatch.setattr(sys, "argv", ["agtoosa", "-C", str(ws), "onboard", "--no-git-hooks"])
    assert cli_main.main() in (0, None)
    assert "of 6: " in capsys.readouterr().err


def test_ctrl_c_says_the_build_did_not_finish(ws, monkeypatch, capsys):
    """DEV-347 AC-4"""
    def stop(*_a, **_k):
        raise KeyboardInterrupt
    monkeypatch.setattr(ParserEngine, "index_workspace", stop)
    assert graph_cmd.cmd_graph_build(SimpleNamespace(clean=False), ws) == 130
    captured = capsys.readouterr()
    assert "Stopped before the graph was finished" in captured.err
    assert "complete" not in captured.out


def test_a_broken_display_does_not_stop_the_build(ws):
    """DEV-347 AC-4"""
    class Broken(Screen):
        def write(self, text):
            raise OSError("closed")

    with IndexProgress(Broken()) as shown:
        stats = ParserEngine().index_workspace(ws, GraphStore(ws / "g.db"), progress=shown.report)
    assert stats.files_indexed == 2


@pytest.mark.parametrize("seconds, text", [(0.4, "0s"), (59, "59s"), (65, "1m 05s"), (3720, "1h 02m")])
def test_spoken_time(seconds, text):
    """DEV-347 AC-1"""
    assert pg.spoken_time(seconds) == text


EVENTS = [{"kind": "changed", "name": "the search box"}, {"kind": "changed", "name": "the search box"},
          {"kind": "check", "name": "search tests", "state": "passed", "command": "pytest token=ghp_abcdefghijklmnopqrstuvwxyz0123456789",
           "request": "private words"}]


def test_a_routine_result_is_at_most_three_plain_lines():
    # DEV-414 AC-1
    text = pg.outcome(EVENTS)
    assert text.splitlines() == ["Changed: the search box.", "Checked: search tests passed."]
    assert len(pg.outcome(EVENTS + [{"kind": "decision", "name": "pick a colour"}]).splitlines()) == 3
    assert "\x1b" not in pg.outcome([{"kind": "changed", "name": "a\x1b[31mred\x1b[0m\r"}])
    assert pg.outcome([]) == "Nothing changed."


def test_states_stay_distinct_and_detail_is_redacted():
    # DEV-414 AC-2
    said = [pg.outcome([{"kind": "check", "name": "t", "state": s}]) for s in ("passed", "reused", "skipped", "failed", "pending", "stale", "queued")]
    assert len(set(said)) == len(said) and "unknown" in pg.outcome([{"kind": "check", "name": "t"}])
    detail = pg.outcome(EVENTS, detail=True)
    assert "command pytest" in detail and "ghp_abc" not in detail and "private words" not in detail
