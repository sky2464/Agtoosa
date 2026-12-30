"""Options of the old generator as Agtoosa commands (DEV-337)."""

import datetime
import hashlib
import json
import os
import re
import shlex
import subprocess
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.core import agent_rules, install_source, local_process, safe_write
from agtoosa.workflow import doctor, hook_guard, live_status, next_router, self_update, workflow_skills
from agtoosa.workflow import setup_transactions as stx
from cli_capture import make_workspace

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    return make_workspace(root)


def cli(capsys, root, *argv):
    capsys.readouterr()
    code = main(["-C", str(root), *argv])
    out = capsys.readouterr()
    return code, out.out, out.err


def tree(root):
    """Every file and folder outside git's own data, with its bytes and mode."""
    keep = lambda p: ".git" not in p.relative_to(root).parts or "hooks" in p.relative_to(root).parts  # noqa: E731
    return {p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mode) if p.is_file() else None
            for p in root.rglob("*") if keep(p)}


# --- hint and status line ------------------------------------------------------------------------

def test_the_hint_is_one_line_with_the_command_and_why(repo, capsys):  # DEV-337 AC-1
    before = tree(repo)
    code, out, _ = cli(capsys, repo, "next", "--hint")
    decision = next_router.decide(repo).to_dict()
    assert code == 0 and out.count("\n") == 1
    assert out.startswith(shlex.join(decision["command"]) if decision["command"] else decision["skill"])
    assert "DEV-001: " in out and " ".join(decision["reason"].split()) in out
    data = json.loads(cli(capsys, repo, "next", "--hint", "--json")[1])
    assert data["hint"] == out.strip() and data["story"] == "DEV-001"
    assert tree(repo) == before


def test_the_hint_names_a_step_without_stories_and_never_dispatches(tmp_path, capsys):  # DEV-337 AC-1
    assert cli(capsys, tmp_path, "next", "--hint")[1].startswith("/ag-plan # No stories yet")
    code, out, err = cli(capsys, tmp_path, "next", "auto", "--hint")
    assert code == 2 and not out and "--hint" in err


def test_a_reason_over_several_lines_stays_on_one():  # DEV-337 AC-1
    assert next_router.hint_line({"command": ["agtoosa", "ship", "a b"], "reason": "one\n two"}) == "agtoosa ship 'a b' # one two"


def _active(root, runs, pid):
    path = root / ".agtoosa" / "runs" / "active.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"story": "DEV-001", "pid": pid, "runs": runs}), encoding="utf-8")


def test_the_status_line_is_short_and_empty_when_nothing_runs(tmp_path, capsys):  # DEV-337 AC-2
    assert cli(capsys, tmp_path, "live-status", "--line")[:2] == (0, "\n")
    live_status.record(tmp_path, {"tool_name": "Edit"})
    assert cli(capsys, tmp_path, "live-status", "--line")[1] == "agent: editing files\n"
    _active(tmp_path, {"WP-1": "running attempt 1", "WP-2": "running attempt 2", "WP-3": "checking"}, os.getpid())
    line = json.loads(cli(capsys, tmp_path, "live-status", "--line", "--json")[1])["line"]
    assert line == "agent: editing files | DEV-001 1 checking, 2 running"
    _active(tmp_path, {f"WP-{n}": f"state{n}\nx" for n in range(60)}, os.getpid())
    line = cli(capsys, tmp_path, "live-status", "--line")[1]
    assert line.count("\n") == 1 and len(line.strip()) < 120
    assert "Agent is editing files" in cli(capsys, tmp_path, "live-status")[1]


def test_a_crashed_or_quiet_dispatch(tmp_path, monkeypatch):  # DEV-337 AC-2
    _active(tmp_path, {"WP-1": "checking"}, os.getpid())
    assert live_status.status_line(tmp_path) == "agent: DEV-001 1 checking"  # quiet, but its process lives
    monkeypatch.setattr(local_process, "pid_running", lambda pid: False)
    assert live_status.status_line(tmp_path) == ""
    live_status.record(tmp_path, {"tool_name": "Read"}, now=datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc))
    assert live_status.status_line(tmp_path) == ""


# --- setup transactions --------------------------------------------------------------------------

def _setup(capsys, root, *argv):
    code, out, err = cli(capsys, root, "setup", "--json", *argv)
    assert code == 0, err
    return json.loads(out)


def test_recover_restores_the_tree_byte_for_byte(repo, capsys):  # DEV-337 AC-3
    (repo / "CLAUDE.md").write_bytes(b"# Mine\r\n\r\nkeep \xff this\r\n")
    (repo / ".claude").mkdir()
    (repo / ".claude" / "settings.json").write_text('{"model":"x"}', encoding="utf-8")
    hook = repo / ".git" / "hooks" / "post-merge"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho mine\n", encoding="utf-8")
    before = tree(repo)
    tid = _setup(capsys, repo, "--git-hooks")["transaction"]
    rows = json.loads(cli(capsys, repo, "setup", "transaction", "status", "--json")[1])["transactions"]
    assert [(r["id"], r["state"]) for r in rows] == [(tid, "done")]
    assert {"AGENTS.md", "CLAUDE.md", ".claude/settings.json", ".git/hooks/pre-commit"} <= set(rows[0]["files"])
    assert ".git/hooks/post-merge" not in rows[0]["files"]
    assert tid in cli(capsys, repo, "setup", "transaction", "status")[1]
    assert cli(capsys, repo, "setup", "transaction", "recover", tid)[0] == 0
    assert tree(repo) == before


def test_runs_are_recovered_newest_first(repo, capsys):  # DEV-337 AC-3
    before = tree(repo)
    first = _setup(capsys, repo, "-t", "agents", "--no-git-hooks")["transaction"]
    (repo / "AGENTS.md").write_text("changed by me\n", encoding="utf-8")
    middle = tree(repo)["AGENTS.md"]
    second = _setup(capsys, repo, "-t", "agents", "--no-git-hooks")["transaction"]
    code, _, err = cli(capsys, repo, "setup", "transaction", "recover", first)
    assert code == 1 and "AGENTS.md" in err
    assert cli(capsys, repo, "setup", "transaction", "recover", second)[0] == 0
    assert tree(repo)["AGENTS.md"] == middle
    assert cli(capsys, repo, "setup", "transaction", "recover", first, "--force")[0] == 0
    assert tree(repo) == before


def test_an_edited_file_is_refused_unless_forced(repo, capsys):  # DEV-337 AC-3
    before = tree(repo)
    tid = _setup(capsys, repo)["transaction"]
    with (repo / "AGENTS.md").open("a", encoding="utf-8") as handle:
        handle.write("my new rule\n")
    after = tree(repo)
    code, out, _ = cli(capsys, repo, "setup", "transaction", "recover", tid, "--json")
    assert code == 1 and "AGENTS.md" in json.loads(out)["error"] and "edited" in json.loads(out)["error"]
    assert tree(repo) == after
    assert cli(capsys, repo, "setup", "transaction", "recover", tid, "--force")[0] == 0
    assert tree(repo) == before


@pytest.mark.parametrize("error,code", [(OSError("disk full"), 1), (KeyboardInterrupt(), 130)])
def test_a_setup_stopped_halfway_recovers(repo, capsys, monkeypatch, error, code):  # DEV-337 AC-3
    before, real, calls = tree(repo), safe_write.write, []

    def breaks(*args, **kwargs):
        calls.append(1)
        if len(calls) == 12:
            raise error
        return real(*args, **kwargs)

    monkeypatch.setattr(safe_write, "write", breaks)
    got, _, err = cli(capsys, repo, "setup")
    monkeypatch.setattr(safe_write, "write", real)
    row = stx.transactions(repo)[0]
    assert got == code and row["state"] == "stopped" and f"recover {row['id']}" in err and tree(repo) != before
    check = doctor.check_setup(repo)
    assert check["status"] == "warn" and row["id"] in check["fix"]
    assert cli(capsys, repo, "setup", "transaction", "recover", row["id"])[0] == 0
    assert tree(repo) == before
    assert doctor.check_setup(repo)["status"] == "ok"


def test_a_killed_setup_recovers_finished_steps_and_asks_about_the_rest(repo):  # DEV-337 AC-3
    before = tree(repo)
    tx = stx.Transaction(repo)
    tx.open()
    (repo / "AGENTS.md").write_text("written by setup\n", encoding="utf-8")
    tx.step()  # and then the process is gone: close() never runs
    assert stx.transactions(repo)[0] == {"id": tx.id, "state": "unfinished", "files": ["AGENTS.md"]}
    (repo / "CLAUDE.md").write_text("half\n", encoding="utf-8")
    with pytest.raises(stx.SetupTransactionError, match="cut off.*CLAUDE.md"):
        stx.recover(repo, tx.id)
    (repo / "CLAUDE.md").unlink()
    assert stx.recover(repo, tx.id)["restored"] == ["AGENTS.md"]
    assert tree(repo) == before


@pytest.mark.skipif(os.name == "nt", reason="needs symbolic links")
def test_a_linked_rules_file_stays_a_link(repo, capsys):  # DEV-337 AC-3
    (repo / "AGENTS.md").write_text("# Mine\n", encoding="utf-8")
    (repo / "CLAUDE.md").symlink_to("AGENTS.md")
    tid = _setup(capsys, repo)["transaction"]
    stx.recover(repo, tid)
    assert (repo / "CLAUDE.md").is_symlink() and (repo / "AGENTS.md").read_text(encoding="utf-8") == "# Mine\n"


def test_a_bad_id_backup_or_record_changes_nothing(repo, capsys):  # DEV-337 AC-3
    (repo / "AGENTS.md").write_text("# Mine\n", encoding="utf-8")
    tid = _setup(capsys, repo)["transaction"]
    for bad in ("nope", "../../docs", ""):
        assert cli(capsys, repo, "setup", "transaction", "recover", bad)[0] == 1
    folder = repo / stx.FOLDER / tid
    after = (repo / "AGENTS.md").read_bytes()
    (folder / "backup" / "AGENTS.md").write_text("tampered", encoding="utf-8")
    with pytest.raises(stx.SetupTransactionError, match="missing or damaged"):
        stx.recover(repo, tid, force=True)
    record = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    record["files"]["../outside"] = {"before": None}
    (folder / "manifest.json").write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(stx.SetupTransactionError, match="outside the project"):
        stx.recover(repo, tid, force=True)
    (folder / "manifest.json").write_text("{", encoding="utf-8")
    assert stx.transactions(repo) == [{"id": tid, "state": "damaged", "files": []}]
    assert (repo / "AGENTS.md").read_bytes() == after


def test_old_records_are_dropped(repo, monkeypatch):  # DEV-337 AC-3
    monkeypatch.setattr(stx, "KEEP", 2)
    ids = []
    for _ in range(4):
        with stx.recording(repo) as tx:
            ids.append(tx.id)
    assert [r["id"] for r in stx.transactions(repo)] == sorted(ids, reverse=True)[:2]


def test_an_agent_cannot_recover_because_that_can_remove_the_guard(repo):  # DEV-337 AC-3
    def allowed(command):
        return hook_guard.evaluate({"tool_name": "Bash", "tool_input": {"command": command}}, repo).allow
    assert allowed("agtoosa setup transaction status") and allowed("agtoosa setup --only rules")
    assert not allowed("agtoosa setup transaction recover x") and not allowed("agtoosa -C . setup transaction  recover x --force")


# --- one part ------------------------------------------------------------------------------------

def _part_of(rel):
    if rel.startswith(".git/hooks/"):
        return "hooks"
    if rel == stx.GUARD_FILE:
        return "guard"
    return "rules" if rel in stx._rule_files("all") else "skills" if rel.endswith(("SKILL.md",)) or "/ag" in rel else "other"


@pytest.mark.parametrize("part", stx.PARTS)
def test_only_one_part_is_touched(repo, capsys, part):  # DEV-337 AC-5
    _setup(capsys, repo, "--git-hooks")
    for rel in ("AGENTS.md", ".claude/settings.json", ".git/hooks/pre-commit", ".agents/skills/ag/SKILL.md", ".cursor/commands/ag.md"):
        path = repo / rel
        path.write_text(path.read_text(encoding="utf-8").replace("agtoosa graph", "agtoosa  graph") + "\n", encoding="utf-8")
    before = {k: v for k, v in tree(repo).items() if v and not k.startswith(".agtoosa/")}
    stamps = {rel: (repo / rel).stat().st_mtime_ns for rel in before}
    _setup(capsys, repo, "--only", part, "--clean")
    after = {k: v for k, v in tree(repo).items() if v and not k.startswith(".agtoosa/")}
    assert {_part_of(rel) for rel in before if after.get(rel) != before[rel]} == {part}
    assert {_part_of(rel) for rel in before if (repo / rel).stat().st_mtime_ns != stamps[rel]} == {part}


def test_clean_keeps_text_around_the_rules_and_removes_leftovers(repo, capsys):  # DEV-337 AC-5
    _setup(capsys, repo, "--no-git-hooks")
    block = agent_rules.AGENT_INSTRUCTIONS_BODY
    old = block.replace("AgToosa", "Older")
    (repo / "AGENTS.md").write_text(f"# Mine\n\nabove\n\n{old}\n\n\nbelow  \n", encoding="utf-8")
    (repo / ".cursor/rules/agtoosa.mdc").write_text(f"{old}\n", encoding="utf-8")
    _setup(capsys, repo, "--only", "rules", "--clean")
    assert (repo / "AGENTS.md").read_text(encoding="utf-8") == f"# Mine\n\nabove\n\n{block}\n\n\nbelow  \n"
    cursor = (repo / ".cursor/rules/agtoosa.mdc").read_text(encoding="utf-8")
    assert cursor.startswith(agent_rules.CURSOR_MDC_HEADER) and cursor.endswith(f"\n{block}\n") and "Older" not in cursor

    skills = repo / ".agents" / "skills"
    for name, text in (("ag-gone", workflow_skills.MANAGED_MARKER), ("mine", "my own")):
        (skills / name).mkdir()
        (skills / name / "SKILL.md").write_text(text, encoding="utf-8")
    _setup(capsys, repo, "--only", "skills")
    assert (skills / "ag-gone").exists()
    _setup(capsys, repo, "--only", "skills", "--clean", "-t", "opencode")
    assert (skills / "ag-gone").exists()  # another target's folder
    tid = _setup(capsys, repo, "--only", "skills", "--clean")["transaction"]
    assert not (skills / "ag-gone").exists() and (skills / "mine" / "SKILL.md").read_text(encoding="utf-8") == "my own"
    stx.recover(repo, tid)
    assert (skills / "ag-gone" / "SKILL.md").exists()


def test_hooks_that_block_still_need_a_yes(repo, capsys):  # DEV-337 AC-5
    res = _setup(capsys, repo, "--only", "hooks", "--clean")
    assert res["hooks_not_added"] == ["pre-commit", "pre-push"] and not (repo / "AGENTS.md").exists()
    assert "agtoosa guard --install-hooks" in cli(capsys, repo, "setup", "--only", "hooks")[1]


@pytest.mark.parametrize("argv,why", [(["--clean"], "--only"), (["--only", "hooks", "--no-git-hooks"], "contradict"),
                                      (["--only", "guard", "-t", "cursor"], "Claude Code")])
def test_options_that_do_not_fit_together(repo, capsys, argv, why):  # DEV-337 AC-5
    before = tree(repo)
    code, _, err = cli(capsys, repo, "setup", *argv)
    assert code == 2 and why in err and tree(repo) == before


def test_every_command_in_the_mapping_exists(capsys):  # DEV-337 AC-5
    text = (ROOT / "docs" / "legacy-migration.md").read_text(encoding="utf-8").split("## Generator options")[1].split("\n## ")[0]
    commands = re.findall(r"^\| .* \| `agtoosa ([^`]+)` \|$", text, re.MULTILINE)
    assert len(commands) == 9 and {"scaffold patterns", "workspace list"} <= set(commands)
    for command in commands:
        words = [w for w in command.split() if not w.startswith("<")]
        path, flags = [w for w in words if not w.startswith("--")], [w for w in words if w.startswith("--")]
        with pytest.raises(SystemExit) as done:
            main([*path, "--help"])
        shown = capsys.readouterr().out
        assert done.value.code == 0 and all(flag in shown for flag in flags), command
        assert path[-1] in shown, command


# --- update --------------------------------------------------------------------------------------

BODY = b"wheel bytes"
GOOD = hashlib.sha256(BODY).hexdigest()


class Shop:
    """A pretend GitHub: serves one release and remembers what was asked for."""

    def __init__(self, version="0.0.9", checksum=GOOD, drop=()):
        self.asked = []
        name = f"agtoosa-{version}-py3-none-any.whl"
        base = f"{self_update.DOWNLOADS}v{version}/"
        files = {name: BODY, f"{name}.sha256": f"{checksum}  {name}\n".encode()}
        self.pages = {base + key: value for key, value in files.items()}
        assets = [{"name": key, "browser_download_url": base + key} for key in files if key not in drop and not key.endswith(tuple(drop))]
        self.pages[self_update.LATEST] = json.dumps({"tag_name": f"v{version}", "assets": assets}).encode()

    def __call__(self, url, limit):
        self.asked.append(url)
        return self.pages[url]


@pytest.fixture
def installs(monkeypatch):
    """Record installer commands instead of running them."""
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: calls.append(list(argv)) or subprocess.CompletedProcess(argv, 0))
    monkeypatch.setattr("shutil.which", lambda name: name if name == "uv" else None)
    monkeypatch.setattr(install_source, "install_method", lambda: "uv")
    monkeypatch.setattr(install_source, "installed_extras", lambda: ("pdf",))
    return calls


def update(tmp_path, shop, current="0.0.6", **flags):
    return self_update.run(tmp_path, current, opener=shop, folder=tmp_path / "releases", **flags)


def test_the_newest_release_is_checked_then_installed(tmp_path, installs, capsys):  # DEV-337 AC-4
    (tmp_path / "releases").mkdir()
    old = tmp_path / "releases" / "agtoosa-0.0.5-py3-none-any.whl"
    old.write_bytes(b"old")
    assert update(tmp_path, Shop()) == 0
    wheel = tmp_path / "releases" / "agtoosa-0.0.9-py3-none-any.whl"
    assert wheel.read_bytes() == BODY and not old.exists()
    assert installs == [["uv", "tool", "install", "--force", f"agtoosa[pdf] @ {wheel.resolve().as_uri()}"]]
    assert "Checksum matches" in capsys.readouterr().out


@pytest.mark.parametrize("current", ["0.0.9", "0.1.0"])
def test_nothing_is_installed_over_the_same_or_a_newer_version(tmp_path, installs, current):  # DEV-337 AC-4
    shop = Shop()
    assert update(tmp_path, shop, current) == 0
    assert installs == [] and shop.asked == [self_update.LATEST]


def test_a_wrong_checksum_is_never_installed(tmp_path, installs):  # DEV-337 AC-4
    for allow in (False, True):
        with pytest.raises(self_update.UpdateError, match="does not match"):
            update(tmp_path, Shop(checksum="0" * 64), allow_unverified=allow)
    assert installs == [] and not (tmp_path / "releases").exists()


@pytest.mark.parametrize("shop", [Shop(drop=(".sha256",)), Shop(checksum="not a checksum")])
def test_a_missing_checksum_needs_a_flag(tmp_path, installs, shop):  # DEV-337 AC-4
    with pytest.raises(self_update.UpdateError, match="--allow-unverified"):
        update(tmp_path, shop)
    assert installs == [] and not any(url.endswith(".whl") for url in shop.asked)
    assert update(tmp_path, shop, allow_unverified=True) == 0 and len(installs) == 1


@pytest.mark.parametrize("current,new,breaking", [
    ("0.0.6", "0.0.7", False), ("0.0.6", "0.1.0", True), ("0.9.0", "1.0.0", True), ("1.2.0", "1.3.0", False), ("1.2.0", "2.0.0", True)])
def test_a_breaking_version_needs_a_flag(tmp_path, installs, current, new, breaking):  # DEV-337 AC-4
    if breaking:
        with pytest.raises(self_update.UpdateError, match="--accept-breaking"):
            update(tmp_path, Shop(new), current)
        assert installs == []
    assert update(tmp_path, Shop(new), current, accept_breaking=breaking) == 0 and len(installs) == 1


def test_a_source_checkout_pulls_and_reinstalls(tmp_path, installs, monkeypatch):  # DEV-337 AC-4
    monkeypatch.setattr(install_source, "install_method", lambda: "pip")
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "agtoosa"\n', encoding="utf-8")
    shop = Shop()
    assert update(tmp_path, shop) == 0
    assert installs == [["git", "pull"], ["uv", "pip", "install", "-e", ".[full]"]] and shop.asked == []
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: installs.append(argv) or subprocess.CompletedProcess(argv, 1))
    with pytest.raises(self_update.UpdateError, match="git pull failed"):
        update(tmp_path, shop)
    assert len(installs) == 3


def test_a_failed_install_tries_the_next_tool_and_then_says_so(tmp_path, installs, monkeypatch):  # DEV-337 AC-4
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: installs.append(argv) or subprocess.CompletedProcess(argv, 1))
    with pytest.raises(self_update.UpdateError, match="could not be installed"):
        update(tmp_path, Shop())
    assert [c[0] == "uv" for c in installs] == [True, False]


def test_strange_answers_are_refused(tmp_path, installs):  # DEV-337 AC-4
    elsewhere = Shop()
    data = json.loads(elsewhere.pages[self_update.LATEST])
    data["assets"][0]["browser_download_url"] = "https://example.com/agtoosa-0.0.9-py3-none-any.whl"
    elsewhere.pages[self_update.LATEST] = json.dumps(data).encode()
    for shop in (elsewhere, lambda url, limit: b"<html>", lambda url, limit: b'{"tag_name": "nightly", "assets": []}'):
        with pytest.raises(self_update.UpdateError):
            update(tmp_path, shop)
    with pytest.raises(self_update.UpdateError, match="HTTPS"):
        self_update.fetch_bytes("http://github.com/x", 10)
    with pytest.raises(self_update.UpdateError, match="HTTPS"):
        self_update._HttpsOnly().redirect_request(None, None, 302, "", {}, "http://example.com/x")
    assert installs == []


def test_the_command_passes_its_flags_and_reports_a_refusal(tmp_path, monkeypatch, capsys):  # DEV-337 AC-4
    seen = {}

    def refuse(root, current, **flags):
        seen.update(flags)
        raise self_update.UpdateError("no")
    monkeypatch.setattr(self_update, "run", refuse)
    for name in ("update", "upgrade"):
        code, _, err = cli(capsys, tmp_path, name, "--allow-unverified", "--accept-breaking")
        assert code == 1 and "❌ no" in err and seen == {"allow_unverified": True, "accept_breaking": True}


def test_help_lists_each_command(capsys):  # DEV-337 AC-1 to AC-5
    assert main(["help", "all"]) == 0
    assert {"next", "live-status", "setup", "update", "scaffold", "workspace"} <= set(capsys.readouterr().out.split())
