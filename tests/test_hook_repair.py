import hashlib
import json
from agtoosa.workflow import hook_guard, hook_repair


def test_preserves_custom_and_requires_active_guard(tmp_path, monkeypatch):  # DEV-394 AC-2
    folder = tmp_path / ".claude"
    (folder / "hooks").mkdir(parents=True)
    script = folder / "hooks/block-dangerous-git.sh"
    script.write_bytes(b"fixture")
    path = folder / "settings.json"
    command = 'echo "$CLAUDE_TOOL_INPUT" | bash .claude/hooks/block-dangerous-git.sh 2>&1'
    old = {"matcher": "Bash", "hooks": [{"type": "command", "command": command}]}
    path.write_text(json.dumps({"hooks": {"PreToolUse": [old]}, "model": "mine"}))
    assert "manual review" in hook_repair.inspect(tmp_path)[0][0]
    monkeypatch.setattr(hook_repair, "SCRIPT", hashlib.sha256(b"fixture").hexdigest())
    assert "replacement required" in hook_repair.inspect(tmp_path)[0][0]
    hook_guard.install_claude_hooks(tmp_path)
    notes, text = hook_repair.inspect(tmp_path)
    assert "verified redundant" in notes[0] and "block-dangerous" not in text
    assert json.loads(text)["model"] == "mine" and hook_guard.PRE_TOOL_COMMAND in text
    for command in ("push --force", "push --mirror", "push --delete origin x", "reset --hard",
                    "clean -fd", "branch -D x", "checkout .", "restore ."):
        event = {"tool_name": "Bash", "tool_input": {"command": "git " + command}}
        assert not hook_guard.evaluate(event, tmp_path).allow
