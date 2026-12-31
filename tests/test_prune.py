"""DEV-312: a prune deletes only what is dead now and leaves the project's tests green."""

import json
import subprocess
import sys

import pytest

from agtoosa.cli.main import main
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.refactor import prune as pr
from agtoosa.refactor.engine import RefactorEngine

CHECK = f"{sys.executable} check.py"


def workspace(root, files):
    root.mkdir(exist_ok=True)
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")
    store = GraphStore(root / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(root, store)
    return store


def functions(count, start=0):
    return "\n\n".join(f"def _part_{n:02}():\n    return {n}\n" for n in range(start, count))


def needing(*names):
    """A test that needs functions no scan can see it use: the name is put together from numbers."""
    codes = [[ord(c) for c in name] for name in names]
    return ("import parts\nfor codes in " + repr(codes) + ":\n    assert ''.join(map(chr, codes)) in vars(parts)\n")


@pytest.fixture
def ten(tmp_path):
    root = tmp_path / "ws"
    store = workspace(root, {"parts.py": functions(10), "check.py": needing("_part_06")})
    return root, store


def test_a_renamed_function_in_use_survives(tmp_path, capsys):
    # DEV-312 AC-1
    root = tmp_path / "ws"
    workspace(root, {"shop.py": "def _old(price):\n    return price\n"})
    text = "def apply_rate(price):\n    return price\n\n\nprint(apply_rate(3))\n"
    (root / "shop.py").write_text(text, encoding="utf-8")
    assert main(["-C", str(root), "refactor", "dead-code", "--apply"]) == 0
    assert (root / "shop.py").read_text(encoding="utf-8") == text
    out = capsys.readouterr().out
    assert "Nothing was changed" in out and "Pruned" not in out


def test_a_moved_function_is_deleted_where_it_is_now_and_new_dead_code_is_named(tmp_path, capsys):
    # DEV-312 AC-1, DEV-312 AC-5
    root = tmp_path / "ws"
    workspace(root, {"shop.py": "def _old():\n    return 1\n\n\ndef _tax():\n    return 2\n\n\nprint(_tax())\n"})
    (root / "shop.py").write_text("import os\n\n\ndef _tax():\n    return 2\n\n\ndef _old():\n    return 1\n\n\nprint(os.name)\n", encoding="utf-8")
    assert main(["-C", str(root), "refactor", "dead-code", "--apply"]) == 0
    left = (root / "shop.py").read_text(encoding="utf-8")
    assert "def " not in left and left.startswith("import os\n") and left.endswith("print(os.name)\n")
    out = capsys.readouterr().out
    assert "_old (shop.py)" in out and "_tax (shop.py)" in out


@pytest.mark.parametrize("mode", ["--apply", "--dry-run"])
def test_a_rescan_that_fails_changes_nothing(tmp_path, monkeypatch, capsys, mode):
    # DEV-312 AC-1
    root = tmp_path / "ws"
    workspace(root, {"shop.py": "def _old():\n    return 1\n"})
    text = "import os\n\n\ndef _old():\n    return 1\n"
    (root / "shop.py").write_text(text, encoding="utf-8")

    def broken(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(ParserEngine, "index_workspace", broken)
    assert main(["-C", str(root), "refactor", "dead-code", mode]) == 1
    assert (root / "shop.py").read_text(encoding="utf-8") == text
    assert "disk full" in capsys.readouterr().out


def test_a_file_that_cannot_be_parsed_is_left_alone(tmp_path):
    # DEV-312 AC-1
    root = tmp_path / "ws"
    store = workspace(root, {"shop.py": "def _old():\n    return 1\n"})
    (root / "shop.py").write_text("def _old():\n    return 1\n\n\ndef broken(:\n", encoding="utf-8")
    res = pr.run_prune(root, store)
    assert res["status"] in ("stopped", "noop") and not res["deleted"]
    assert (root / "shop.py").read_text(encoding="utf-8").endswith("broken(:\n")


def test_tests_that_fail_before_stop_the_prune(ten, capsys):
    # DEV-312 AC-6
    root, _ = ten
    (root / "check.py").write_text("raise SystemExit('red already')\n", encoding="utf-8")
    assert main(["-C", str(root), "refactor", "dead-code", "--apply", "--test", CHECK]) == 1
    assert (root / "parts.py").read_text(encoding="utf-8") == functions(10)
    out = capsys.readouterr().out
    assert "already fail" in out and "red already" in out
    assert not (root / ".agtoosa" / "refactor_backups").exists()


def test_only_the_function_the_tests_need_is_put_back(ten, capsys):
    # DEV-312 AC-6, DEV-312 AC-8, DEV-312 AC-10
    root, _ = ten
    assert main(["-C", str(root), "refactor", "dead-code", "--apply", "--test", CHECK]) == 0
    left = (root / "parts.py").read_text(encoding="utf-8")
    assert "def _part_06():\n    return 6\n" in left and left.count("def ") == 1
    out = capsys.readouterr().out
    assert "Pruned 9" in out and "Needs Review: _part_06 (parts.py): your tests need it" in out and "Your tests pass" in out
    subprocess.run([sys.executable, "check.py"], cwd=root, check=True)
    backups = RefactorEngine(root).list_backups()
    assert len(backups) == 1 and RefactorEngine(root).rollback(backups[0]["plan_id"])
    assert (root / "parts.py").read_text(encoding="utf-8") == functions(10)


@pytest.mark.parametrize("needed", [("_part_00", "_part_09"), ("_part_04", "_part_05"), ("_part_09",)])
def test_every_needed_function_is_found_within_the_limit(ten, needed):
    # DEV-312 AC-8
    root, store = ten
    (root / "check.py").write_text(needing(*needed), encoding="utf-8")
    res = pr.run_prune(root, store, test_command=CHECK)
    assert res["status"] == "applied" and [k["name"] for k in res["kept"]] == list(needed)
    assert len(res["deleted"]) == 10 - len(needed)


def test_a_single_needed_function_leaves_no_trace(tmp_path):
    # DEV-312 AC-8
    root = tmp_path / "ws"
    store = workspace(root, {"parts.py": functions(1), "check.py": needing("_part_00")})
    res = pr.run_prune(root, store, test_command=CHECK)
    assert res["status"] == "noop" and res["kept"][0]["reason"] == "your tests need it"
    assert (root / "parts.py").read_text(encoding="utf-8") == functions(1)
    assert RefactorEngine(root).list_backups() == []


def test_too_many_runs_put_everything_back(tmp_path):
    # DEV-312 AC-8
    root = tmp_path / "ws"
    store = workspace(root, {"parts.py": functions(16), "check.py": needing(*[f"_part_{n:02}" for n in range(0, 16, 2)])})
    res = pr.run_prune(root, store, test_command=CHECK)
    assert res["status"] == "stopped" and "10 extra test runs" in res["error"]
    assert (root / "parts.py").read_text(encoding="utf-8") == functions(16)


def test_without_a_test_command_it_says_so(ten, capsys):
    # DEV-312 AC-7
    root, _ = ten
    assert main(["-C", str(root), "refactor", "dead-code", "--apply"]) == 0
    out = capsys.readouterr().out
    assert "Pruned 10" in out and "Tests were not run" in out and "test_command" in out


def test_the_saved_command_is_used_unless_the_repository_brought_it(ten):
    # DEV-312 AC-6
    root, store = ten
    (root / ".agtoosa" / "dispatch.json").write_text(json.dumps({"test_command": CHECK}), encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-f", ".agtoosa/dispatch.json"], check=True)
    res = pr.run_prune(root, store)
    assert res["status"] == "stopped" and "tracked by git" in res["error"]
    subprocess.run(["git", "-C", str(root), "rm", "-q", "--cached", ".agtoosa/dispatch.json"], check=True)
    assert [k["name"] for k in pr.run_prune(root, store)["kept"]] == ["_part_06"]


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_a_dry_run_never_runs_the_tests(ten, ending):
    # DEV-351 AC-4
    # DEV-312 AC-6
    root, store = ten
    (root / "check.py").write_text("open('ran', 'w')\n", encoding="utf-8")
    (root / "parts.py").write_bytes(functions(10).encode().replace(b"\n", ending))
    before = {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}
    preview = pr.run_prune(root, store, dry_run=True, test_command=CHECK)
    assert preview["status"] == "dry_run" and preview["diffs"]
    assert {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()} == before
    assert not (root / "ran").exists()


def second_run(monkeypatch, act):
    """Call ``act`` during the first test run after the deletion."""
    runs = []

    def fake(self):
        runs.append(1)
        return act() if len(runs) == 2 else True
    monkeypatch.setattr(pr._Trial, "tests_pass", fake)


def test_an_interrupt_puts_the_files_back(ten, monkeypatch):
    # DEV-312 AC-9
    root, store = ten

    def stop():
        assert "def " not in (root / "parts.py").read_text(encoding="utf-8")
        raise KeyboardInterrupt
    second_run(monkeypatch, stop)
    res = pr.run_prune(root, store, test_command=CHECK)
    assert res["status"] == "stopped" and "interrupted" in res["error"]
    assert (root / "parts.py").read_text(encoding="utf-8") == functions(10)
    assert not (root / ".agtoosa" / pr.LOCK_NAME).exists()


def test_an_edit_made_while_the_tests_ran_is_never_overwritten(tmp_path, monkeypatch):
    # DEV-312 AC-9
    root = tmp_path / "ws"
    store = workspace(root, {"parts.py": functions(4), "more.py": "def _other():\n    return 1\n"})

    def edit():
        (root / "parts.py").write_text("mine = 1\n", encoding="utf-8")
        return False
    second_run(monkeypatch, edit)
    res = pr.run_prune(root, store, test_command=CHECK)
    assert res["status"] == "stopped" and "parts.py" in res["error"] and res["backup_id"] in res["error"]
    assert (root / "parts.py").read_text(encoding="utf-8") == "mine = 1\n"
    assert (root / "more.py").read_text(encoding="utf-8") == "def _other():\n    return 1\n"


def test_an_edit_during_the_first_run_is_scanned_again(ten, monkeypatch):
    # DEV-312 AC-1
    root, store = ten

    def first(self):
        (root / "parts.py").write_text(functions(10) + "\n\nprint(_part_03())\n", encoding="utf-8")
        monkeypatch.setattr(pr._Trial, "tests_pass", lambda self: True)
        return True
    monkeypatch.setattr(pr._Trial, "tests_pass", first)
    res = pr.run_prune(root, store, test_command=CHECK)
    assert len(res["deleted"]) == 9 and "def _part_03" in (root / "parts.py").read_text(encoding="utf-8")


def test_the_only_method_of_a_class_in_use_does_not_block_the_rest(tmp_path):
    # DEV-312 AC-5
    root = tmp_path / "ws"
    store = workspace(root, {"parts.py": "class Box:\n    def _gone(self):\n        return 1\n\n\n" + functions(3) + "\n\nprint(Box())\n"})
    res = pr.run_prune(root, store)
    assert len(res["deleted"]) == 3 and "syntax" in res["kept"][0]["reason"]
    compile((root / "parts.py").read_text(encoding="utf-8"), "parts.py", "exec")


def test_two_prunes_never_run_at_once(ten, monkeypatch):
    # DEV-312 AC-1
    root, store = ten
    seen = []

    def again(self):
        seen.append(pr.run_prune(root, store, test_command=CHECK))
        return True
    monkeypatch.setattr(pr._Trial, "tests_pass", again)
    assert pr.run_prune(root, store, test_command=CHECK)["status"] == "applied"
    assert all(r["status"] == "stopped" and "another prune" in r["error"] for r in seen)


def test_prunes_in_the_same_second_keep_their_own_backups(tmp_path):
    # DEV-312 AC-10
    root = tmp_path / "ws"
    store = workspace(root, {"parts.py": functions(2)})
    first = pr.run_prune(root, store)
    (root / "parts.py").write_text(functions(3), encoding="utf-8")
    second = pr.run_prune(root, store)
    assert first["backup_id"] != second["backup_id"]
    engine = RefactorEngine(root)
    assert engine.rollback(second["backup_id"]) and (root / "parts.py").read_text(encoding="utf-8") == functions(3)
    assert engine.rollback(first["backup_id"]) and (root / "parts.py").read_text(encoding="utf-8") == functions(2)


def one(root, capsys, *args):
    code = main(["-C", str(root), "refactor", "dead-code", "--json", *args])
    return code, json.loads(capsys.readouterr().out)


def test_only_the_named_symbol_is_removed(ten, capsys):
    # DEV-364 AC-2
    root, _ = ten
    code, res = one(root, capsys, "--apply", "--only", "parts.py:_part_03")
    assert (code, res["status"], res["deleted"]) == (0, "applied", [{"name": "_part_03", "path": "parts.py"}])
    left = (root / "parts.py").read_text(encoding="utf-8")
    assert "_part_03" not in left and left.count("def ") == 9
    assert RefactorEngine(root).rollback(res["backup_id"])
    assert (root / "parts.py").read_text(encoding="utf-8") == functions(10)


def test_a_preview_of_one_symbol_changes_nothing(ten, capsys):
    # DEV-364 AC-2
    root, _ = ten
    code, res = one(root, capsys, "--dry-run", "--only", "parts.py:_part_03")
    assert (code, res["status"]) == (0, "dry_run") and "_part_03" in res["diffs"]["parts.py"]
    assert main(["-C", str(root), "refactor", "dead-code", "--dry-run", "--only", "parts.py:_part_03"]) == 0
    assert "Would remove _part_03 (parts.py)" in capsys.readouterr().out
    assert (root / "parts.py").read_text(encoding="utf-8") == functions(10)


def test_a_symbol_the_tests_need_is_kept_with_the_reason(ten, capsys):
    # DEV-364 AC-2
    root, _ = ten
    code, res = one(root, capsys, "--apply", "--test", CHECK, "--only", "parts.py:_part_06")
    assert (code, res["status"]) == (1, "noop") and "your tests need it" in res["error"]
    assert (root / "parts.py").read_text(encoding="utf-8") == functions(10)


@pytest.mark.parametrize("args, reason", [
    (("--apply", "--only", "parts.py:used"), "in use or no longer there"),
    (("--apply", "--only", "parts.py"), "is not PATH:NAME"),
    (("--apply", "--only", ":x"), "is not PATH:NAME"),
    (("--apply", "--only", "../parts.py:_part_01"), "outside the workspace"),
    (("--only", "parts.py:_part_01"), "needs --apply or --dry-run"),
])
def test_a_wrong_choice_changes_nothing_and_says_why(ten, capsys, args, reason):
    # DEV-364 AC-2
    root, _ = ten
    code, res = one(root, capsys, *args)
    assert code == 1 and reason in res["error"] and not res["deleted"]
    assert main(["-C", str(root), "refactor", "dead-code", *args]) == 1
    assert reason in capsys.readouterr().out
    assert (root / "parts.py").read_text(encoding="utf-8") == functions(10)


def test_the_line_picks_one_of_two_symbols_with_the_same_name(tmp_path, capsys, monkeypatch):
    # DEV-364 AC-2: the scan seldom lists both, so the report is given here.
    from agtoosa.refactor.dead_code import DeadCodeReport, ZombieSymbol
    root = tmp_path / "ws"
    text = "if 1:\n    def _twin():\n        return 1\n    x = 1\nelse:\n    def _twin():\n        return 2\n    x = 2\n"
    workspace(root, {"twins.py": text})
    twins = [ZombieSymbol(f"t{n}", "_twin", "function", "twins.py", n, n + 1, "high", "no callers", 2, True, []) for n in (2, 6)]
    monkeypatch.setattr(pr.DeadCodePruner, "analyze", lambda self, **k: DeadCodeReport(2, 2, 4, {"high": 2}, twins))
    for choice in ("twins.py:_twin", "twins.py:_twin:3"):
        code, res = one(root, capsys, "--apply", "--only", choice)
        assert code == 1 and "defined more than once (lines 2, 6)" in res["error"]
    assert (root / "twins.py").read_text(encoding="utf-8") == text
    code, res = one(root, capsys, "--apply", "--only", "twins.py:_twin:6")
    left = (root / "twins.py").read_text(encoding="utf-8")
    assert code == 0 and "return 1" in left and "return 2" not in left


def test_a_symbol_is_read_from_its_short_form():
    # DEV-364 AC-2
    assert pr.parse_symbol("src/a.py:f") == ("src/a.py", "f", 0)
    assert pr.parse_symbol("src/a.py:C.f:12") == ("src/a.py", "C.f", 12)
    with pytest.raises(ValueError):
        pr.parse_symbol("12")
