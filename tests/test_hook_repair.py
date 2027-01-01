import hashlib
import json

import pytest

from agtoosa.workflow import hook_guard, hook_repair

STOP = "echo '💡 AgToosa: Remember to update Docs/Master-Plan.md before ending your session.'"
COMMIT = ("if echo \"$CLAUDE_TOOL_INPUT\" | python3 -c 'import json,sys; d=json.load(sys.stdin); exit(0 if \"git commit\" in "
          "d.get(\"command\",\"\") else 1)' 2>/dev/null; then echo '🔒 AgToosa gate: ensure all tests pass before committing.'; fi")
GIT = 'echo "$CLAUDE_TOOL_INPUT" | bash .claude/hooks/block-dangerous-git.sh 2>&1'
SIZE = ("python3 -c \"import json,sys,os; d=json.load(sys.stdin); f=d.get('file_path',''); n=len(open(f).readlines()) if f and "
        "os.path.exists(f) else 0; print(f'\\u26a0\\ufe0f  AgToosa: {f} has {n} lines (>500). Consider splitting.') "
        "if n>500 else None\" 2>/dev/null || true")


def hook(command):
    return {"type": "command", "command": command}


def originals():
    """The hooks of the AgToosa-legacy 3f0ea7a template."""
    return {"Stop": [{"hooks": [hook(STOP)]}],
            "PreToolUse": [{"matcher": "Bash", "hooks": [hook(COMMIT), hook(GIT)]}],
            "PostToolUse": [{"matcher": "Write", "hooks": [hook(SIZE)]}]}


def project(root, hooks, monkeypatch, guard=True, **style):
    folder = root / ".claude"
    (folder / "hooks").mkdir(parents=True, exist_ok=True)
    (folder / "hooks/block-dangerous-git.sh").write_bytes(b"fixture")
    monkeypatch.setattr(hook_repair, "SCRIPT", hashlib.sha256(b"fixture").hexdigest())
    path = folder / "settings.json"
    path.write_text(json.dumps({"model": "mine", "hooks": hooks, "zeta": 1}), encoding="utf-8")
    if guard:
        hook_guard.install_claude_hooks(root)
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_bytes((json.dumps(data, **{"indent": 2, **style}) + "\n").encode("utf-8"))
    return path


def test_the_fixture_is_the_real_template():  # DEV-396 AC-1
    found = {hashlib.sha256(c.encode("utf-8")).hexdigest() for c in (STOP, COMMIT, GIT, SIZE)}
    assert found == set(hook_repair.ORIGINALS)


def test_all_four_originals_go(tmp_path, monkeypatch):  # DEV-396 AC-1
    path = project(tmp_path, originals(), monkeypatch)
    removed, kept, text = hook_repair.inspect(tmp_path)
    assert [r.split(":")[0] for r in removed] == ["Stop #1", "PreToolUse #1", "PreToolUse #2", "PostToolUse #1"]
    left = json.loads(text)
    assert not kept and list(left) == ["model", "hooks", "zeta"] and list(left["hooks"]) == ["PreToolUse"]
    assert hook_guard.PRE_TOOL_COMMAND in text and "AgToosa" not in text
    path.write_text(text, encoding="utf-8")
    assert hook_repair.inspect(tmp_path) == ([], [], None)


@pytest.mark.parametrize("change", ["command", "matcher", "entry", "item", "event"])
def test_a_changed_hook_stays_and_the_others_go(tmp_path, monkeypatch, change):  # DEV-396 AC-2
    hooks = originals()
    entry = hooks["PostToolUse"][0]
    if change == "command":
        entry["hooks"][0]["command"] += " # mine"
    elif change == "matcher":
        entry["matcher"] = "Write|Edit"
    elif change == "entry":
        entry["note"] = "mine"
    elif change == "item":
        entry["hooks"][0]["timeout"] = 5
    else:
        hooks["SubagentStop"] = hooks.pop("PostToolUse")
    project(tmp_path, hooks, monkeypatch)
    removed, kept, text = hook_repair.inspect(tmp_path)
    assert len(removed) == 3 and len(kept) == 1 and "custom" in kept[0]
    assert entry in json.loads(text)["hooks"]["SubagentStop" if change == "event" else "PostToolUse"]


@pytest.mark.parametrize("style", [{"indent": 4}, {"ensure_ascii": False}, {"indent": "\t"}])
def test_the_file_keeps_its_own_style(tmp_path, monkeypatch, style):  # DEV-396 AC-2
    hooks = originals()
    hooks["Notification"] = [{"hooks": [hook("echo 'AgToosa é mine'")]}]
    path = project(tmp_path, hooks, monkeypatch, **style)
    before = path.read_text(encoding="utf-8")
    _, kept, text = hook_repair.inspect(tmp_path)
    assert kept == ["Notification #1: changed or custom hook"]
    assert set(text.splitlines()) <= set(before.splitlines()) | {line.rstrip(",") for line in before.splitlines()}


def test_unusual_formatting_is_not_rewritten_around_a_custom_hook(tmp_path, monkeypatch):  # DEV-396 AC-2
    hooks = originals()
    hooks["Notification"] = [{"hooks": [hook("echo AgToosa mine")]}]
    path = project(tmp_path, hooks, monkeypatch)
    path.write_text(path.read_text(encoding="utf-8").replace('"model": "mine"', '"model":   "mine"'), encoding="utf-8")
    removed, kept, text = hook_repair.inspect(tmp_path)
    assert not removed and text is None and len(kept) == 5


def test_the_git_blocker_needs_its_script_and_the_guard(tmp_path, monkeypatch):  # DEV-396 AC-1
    project(tmp_path, originals(), monkeypatch, guard=False)
    removed, kept, text = hook_repair.inspect(tmp_path)
    assert len(removed) == 3 and "guard first" in kept[0] and GIT in json.loads(text)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    hook_guard.install_claude_hooks(tmp_path)
    (tmp_path / ".claude/hooks/block-dangerous-git.sh").write_text("mine")
    assert "script was changed" in hook_repair.inspect(tmp_path)[1][0]


@pytest.mark.parametrize("text", ["{", "[]", '{"hooks": []}'])
def test_malformed_settings_stay(tmp_path, text):  # DEV-396 AC-2
    path = tmp_path / ".claude/settings.json"
    path.parent.mkdir()
    path.write_text(text)
    removed, kept, content = hook_repair.inspect(tmp_path)
    assert not removed and content is None and "malformed" in kept[0] and path.read_text() == text


def test_codex_hooks_are_reported_only(tmp_path):  # DEV-396 AC-3
    path = tmp_path / ".codex/hooks.json"
    path.parent.mkdir()
    hooks = originals()
    hooks["PreToolUse"][0]["hooks"][1]["command"] = "echo x | bash '/Users/me/app/.codex/hooks/block-dangerous-git.sh' 2>&1"
    hooks["Stop"][0]["hooks"].append(hook("echo mine"))
    path.write_text(json.dumps({"hooks": hooks}))
    before = path.read_bytes()
    found = hook_repair.codex(tmp_path)
    assert len(found) == 4 and found[0].startswith(".codex/hooks.json Stop #1") and "/Users/me" not in str(found)
    assert path.read_bytes() == before
    path.write_text("{")
    assert "malformed" in hook_repair.codex(tmp_path)[0]


def test_the_guard_covers_what_the_old_blocker_did(tmp_path):  # DEV-394 AC-2
    for command in ("push --force", "push --mirror", "push --delete origin x", "reset --hard",
                    "clean -fd", "branch -D x", "checkout .", "restore ."):
        event = {"tool_name": "Bash", "tool_input": {"command": "git " + command}}
        assert not hook_guard.evaluate(event, tmp_path).allow


def codex_project(root, extra=None, text=None):
    guard = f"echo \"$CLAUDE_TOOL_INPUT\" | bash '{root.resolve()}/.codex/hooks/block-dangerous-git.sh' 2>&1"
    hooks = {"PreToolUse": [{"matcher": "Bash", "hooks": [hook(COMMIT), hook(guard)] + (extra or [])}],
             "PostToolUse": [{"matcher": "Write", "hooks": [hook(SIZE)]}],
             "Stop": [{"hooks": [hook(STOP)]}]}
    path = root / hook_repair.CODEX
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text is not None else json.dumps({"hooks": hooks}, indent=2) + "\n", encoding="utf-8")
    return path, guard


def test_codex_notices_go_and_the_git_guard_and_custom_hooks_stay(tmp_path):  # DEV-408 AC-8
    mine = hook("echo 'my AgToosa note'")
    path, guard = codex_project(tmp_path, extra=[mine])
    before = path.read_bytes()
    removed, kept, content = hook_repair.inspect_codex(tmp_path)
    assert path.read_bytes() == before  # inspecting changes nothing
    assert removed == ["PreToolUse #1: original AgToosa hook", "PostToolUse #1: original AgToosa hook",
                       "Stop #1: original AgToosa hook"]
    assert any("git guard kept" in note for note in kept) and any("changed or custom" in note for note in kept)
    data = json.loads(content)
    assert data["hooks"] == {"PreToolUse": [{"matcher": "Bash", "hooks": [hook(guard), mine]}]}
    assert content.endswith("\n") and "  " in content  # the file's own style


def test_codex_guard_of_another_folder_is_custom(tmp_path):  # DEV-408 AC-8
    path, guard = codex_project(tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["hooks"]["PreToolUse"][0]["hooks"][1]["command"] = guard.replace(str(tmp_path.resolve()), "/elsewhere")
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    kept = hook_repair.inspect_codex(tmp_path)[1]
    assert any("changed or custom" in note for note in kept)


@pytest.mark.parametrize("text", ["{not json", json.dumps({"hooks": []})])
def test_malformed_codex_file_blocks_without_rewriting(tmp_path, text):  # DEV-408 AC-8
    path, _ = codex_project(tmp_path, text=text)
    assert hook_repair.inspect_codex(tmp_path) == ([], [f"{hook_repair.CODEX}: malformed or unreadable; check it by hand"], None)
    assert path.read_text(encoding="utf-8") == text


def test_no_codex_file_is_nothing(tmp_path):  # DEV-408 AC-8
    assert hook_repair.inspect_codex(tmp_path) == ([], [], None)
