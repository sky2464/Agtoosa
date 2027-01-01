import json
import subprocess

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import legacy_migrate as lm


def git(root, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args], cwd=root, check=True,
                          capture_output=True).stdout


def write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def commit(root):
    if not (root / ".git").exists():
        git(root, "init", "-q")
        git(root, "config", "core.autocrlf", "false")
    git(root, "add", "-A", "-f", ".")
    git(root, "commit", "-qm", "fixture")


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and not {".git", ".agtoosa"} & set(p.relative_to(root).parts)}


SPEC = "# {0}: x\n## Acceptance Criteria\n| ID | Criterion |\n|---|---|\n| OLD-1 | live |\n"
LINK = ("README.md", "[gone](Docs/Context/gone.md)\n")
TAKEN = ("Docs/legacy/AgToosa_Old.md", "already here\n")


def broken(root, *names):
    write(root, "Docs/Context/start.md", "hello\n")
    write(root, "Docs/AgToosa_Old.md", "old\n")
    if "link" in names:
        write(root, *LINK)
    if "taken" in names:
        write(root, *TAKEN)
    if "ids" in names:
        for story in ("DEV-001", "DEV-002"):
            write(root, f"Docs/specs/spec-{story}-x.md", SPEC.format(story))
        write(root, "notes.md", "OLD-1 is unclear\nso is OLD-1 here\n")
    commit(root)


def test_every_blocker_is_listed_at_once(tmp_path, monkeypatch, capsys):  # DEV-398 AC-1 AC-2
    broken(tmp_path, "link", "taken", "ids")
    write(tmp_path, "Docs/AgToosa_Old.md", "edited\n")
    monkeypatch.chdir(tmp_path)
    before, index = tree(tmp_path), git(tmp_path, "ls-files", "-s")
    assert main(["migrate", "--json", "legacy", "--convert-ids"]) == 1
    found = json.loads(capsys.readouterr().out)
    assert found["dry_run"] and found["operations"] and [r["path"] for r in found["references"]] == ["README.md"] and found["kept"] == []
    assert [item["path"] for item in found["blockers"]] == ["README.md", "docs/legacy/AgToosa_Old.md", "notes.md:1", "notes.md:2", ""]
    assert all(item["problem"] and item["fix"] for item in found["blockers"])
    assert "--skip-case-fix" in found["blockers"][0]["fix"] and "--convert-ids" in found["blockers"][2]["fix"]
    assert "Docs/AgToosa_Old.md" in found["blockers"][-1]["problem"]
    for args in ([], ["--apply"]):
        assert main(["migrate", "legacy", "--convert-ids", *args]) == 1
        text = capsys.readouterr().out
        assert all(part in text for part in ("README.md", "destination collision", "notes.md:2", "staged"))
    assert tree(tmp_path) == before and git(tmp_path, "ls-files", "-s") == index and not (tmp_path / ".agtoosa").exists()


@pytest.mark.parametrize("name,flags", [("link", {}), ("taken", {}), ("ids", {"convert_ids": True})])
def test_each_blocker_alone_stops_apply(name, flags, tmp_path):  # DEV-398 AC-1 AC-2
    broken(tmp_path, name)
    before = tree(tmp_path)
    assert lm.report(tmp_path, **flags)["blockers"]
    with pytest.raises(lm.MigrateError, match="migration blocked"):
        lm.apply(tmp_path, **flags)
    assert tree(tmp_path) == before and not (tmp_path / ".agtoosa").exists()


def test_leaving_the_conversion_out_clears_its_blockers(tmp_path):  # DEV-398 AC-1
    broken(tmp_path, "ids")
    assert not lm.report(tmp_path)["blockers"] and lm.apply(tmp_path)["id"]


def test_two_names_that_differ_only_in_case(tmp_path):  # DEV-398 AC-1
    write(tmp_path, "Docs/Context/start.md", "one\n")
    commit(tmp_path)
    blob = git(tmp_path, "hash-object", "-w", "Docs/Context/start.md").decode().strip()
    git(tmp_path, "update-index", "--add", "--cacheinfo", f"100644,{blob},docs/context/START.md")
    blockers = lm.report(tmp_path)["blockers"]
    assert any("case collision" in item["problem"] and "--skip-case-fix" in item["fix"] for item in blockers)


# ---- DEV-408: a DreamToosa-shaped project ---------------------------------------------------------
def dream(root):
    guard = f"echo \"$CLAUDE_TOOL_INPUT\" | bash '{root.resolve()}/.codex/hooks/block-dangerous-git.sh' 2>&1"
    stop = "echo '💡 AgToosa: Remember to update Docs/Master-Plan.md before ending your session.'"
    write(root, "Docs/Master-Plan.md", "plan\n")
    write(root, "Docs/Context/tech-stack.md", "stack\n")
    write(root, "Docs/tools/agtoosa-verify.sh", "# usage: Docs/agtoosa-verify.sh\ncat Docs/Context/tech-stack.md\n"
                                                "cat Docs/nowhere/ghost.md\n")
    write(root, "tests/test_x.py", "P = 'Docs/Master-Plan.md'\n")
    write(root, "README.md", "read Docs/Master-Plan.md\n")
    write(root, "reports/r.md", "old Docs/Master-Plan.md\n")
    write(root, ".codex/hooks.json", json.dumps({"hooks": {
        "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": guard}]}],
        "Stop": [{"hooks": [{"type": "command", "command": stop}]}]}}, indent=2) + "\n")
    commit(root)


def test_rewrite_refs_is_backed_up_and_revert_restores_bytes(tmp_path):  # DEV-408 AC-5
    dream(tmp_path)
    before = tree(tmp_path)
    plain = lm.report(tmp_path)
    assert not any(op.get("rewrites") for op in plain["operations"])
    result = lm.apply(tmp_path, rewrite_refs=True)
    assert (tmp_path / "tests/test_x.py").read_text(encoding="utf-8") == "P = 'docs/Master-Plan.md'\n"
    script = (tmp_path / "docs/tools/agtoosa-verify.sh").read_text(encoding="utf-8").splitlines()
    assert script == ["# usage: docs/tools/agtoosa-verify.sh", "cat docs/context/tech-stack.md", "cat Docs/nowhere/ghost.md"]
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == "read Docs/Master-Plan.md\n"  # documents are listed only
    assert (tmp_path / "reports/r.md").read_text(encoding="utf-8") == "old Docs/Master-Plan.md\n"  # history never
    assert (tmp_path / result["backup"] / "tests/test_x.py").read_bytes() == before["tests/test_x.py"]
    lm.revert(tmp_path, result["id"])
    after = tree(tmp_path)
    assert {k.lower(): v for k, v in after.items()} == {k.lower(): v for k, v in before.items()}


def test_history_is_left_out_unless_asked(tmp_path):  # DEV-408 AC-7
    dream(tmp_path)
    found = lm.report(tmp_path)
    assert "reports/r.md" not in lm.notes(found) and "History left out: 1 refs in 1 file(s)" in lm.notes(found)
    found = lm.report(tmp_path, include_history=True)
    assert "History, left as it is:\n  reports/r.md — 1 ref" in lm.notes(found)


def test_codex_hooks_are_a_modify_step(tmp_path):  # DEV-408 AC-8
    dream(tmp_path)
    found = lm.report(tmp_path)
    step = next(op for op in found["operations"] if op["dst"] == ".codex/hooks.json")
    assert step["op"] == "modify" and step["actions"] == ["Stop #1: original AgToosa hook"]
    assert any("git guard kept" in note for note in found["kept"])
    result = lm.apply(tmp_path)
    data = json.loads((tmp_path / ".codex/hooks.json").read_text(encoding="utf-8"))
    assert list(data["hooks"]) == ["PreToolUse"]
    lm.revert(tmp_path, result["id"])


def test_malformed_codex_hooks_block_with_a_fix(tmp_path):  # DEV-408 AC-8
    dream(tmp_path)
    write(tmp_path, ".codex/hooks.json", "{broken")
    commit(tmp_path)
    found = lm.report(tmp_path)
    assert any(b["path"] == ".codex/hooks.json" and "--keep-legacy-hooks" in b["fix"] for b in found["blockers"])


def test_lists_are_grouped_with_a_summary(tmp_path):  # DEV-408 AC-9
    dream(tmp_path)
    found = lm.report(tmp_path)
    text = lm.notes(found)
    assert "  tests/test_x.py — 1 ref" in text and "tests/test_x.py:1" not in text
    assert "Already broken before this migration; fix by hand:\n  Docs/tools/agtoosa-verify.sh:3 Docs/nowhere/ghost.md" in text
    assert "tests/test_x.py:1 Docs/Master-Plan.md" in lm.notes(found, verbose=True)
    line = lm.summary(found, len(found["operations"]))
    assert line.startswith("Summary: ") and "1 already broken" in line and "1 history skipped" in line
    done = lm.report(tmp_path, rewrite_refs=True)
    assert "Rewritten by --rewrite-refs:" in lm.notes(done) and "code refs rewritten" in lm.summary(done, 1)


def test_cli_preview_has_no_empty_arrow_and_ends_with_the_command(tmp_path, capsys):  # DEV-408 AC-1 AC-9 AC-10
    dream(tmp_path)
    capsys.readouterr()
    assert main(["-C", str(tmp_path), "migrate", "legacy"]) == 0
    out = capsys.readouterr().out
    assert " -> " in out and not any(part.strip().endswith(":") and "->" in part for part in out.splitlines())
    assert all(not line.strip().startswith(("modify:  ->", "modify  ->")) for line in out.splitlines())
    assert "  rename Docs -> docs" in out and "  modify .codex/hooks.json (removes 1 old hook)" in out
    assert lm.CASE_NOTE in out
    tail = out.rstrip().splitlines()
    assert tail[-2].startswith("Summary: ") and tail[-1] == "Apply with: agtoosa migrate legacy --apply --rewrite-refs"
    assert main(["-C", str(tmp_path), "migrate", "legacy", "--verbose"]) == 0
    assert "tests/test_x.py:1 Docs/Master-Plan.md" in capsys.readouterr().out


def test_step_line_for_each_kind():  # DEV-408 AC-1
    assert lm.step_line({"op": "case", "src": "Docs", "dst": "docs"}) == "rename Docs -> docs"
    assert lm.step_line({"op": "move", "src": "a", "dst": "b"}) == "move a -> b"
    assert lm.step_line({"op": "modify", "src": "", "dst": "x.py", "rewrites": 3, "result": "h"}) == "modify x.py (3 paths)"
    assert lm.step_line({"op": "create", "src": "", "dst": "AGENTS.md", "platform": "codex"}) == \
        "create AGENTS.md (adds the AgToosa rules block)"
    assert lm.step_line({"op": "modify", "src": "", "dst": "R.md", "result": "h"}) == "modify R.md (fixes links)"
