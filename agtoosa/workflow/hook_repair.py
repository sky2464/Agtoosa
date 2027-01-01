"""Classify legacy settings by identity, never by executing workspace scripts."""
import hashlib
import json

from agtoosa.workflow import hook_guard, project_layout

# AgToosa-legacy 3f0ea7a template/.claude/settings.json and hooks/block-dangerous-git.sh.
COMMAND = "9f627b51708092f21c794a9575f99ac6a94483427d7a5750c55ff6f241b62335"
SCRIPT = "d9e1606f803b040cb7c43f2e192e3ec4a786d20c1db3043df2c874659fa1f120"


def inspect(root):
    path = root / ".claude/settings.json"
    if not path.exists():
        return [], None
    if path.is_symlink() or path.parent.is_symlink():
        return ["manual review: linked settings"], None
    try:
        original = path.read_bytes()
        settings = json.loads(original)
        groups = settings.get("hooks", {})
        active = any(entry.get("matcher") in ("Bash", "Bash|Write|Edit|MultiEdit|NotebookEdit|WebFetch|WebSearch")
                     and {"type": "command", "command": hook_guard.PRE_TOOL_COMMAND} in entry["hooks"]
                     for entry in groups.get("PreToolUse", [])) and not settings.get("disableAllHooks")
        notes = []
        for event, entries in groups.items():
            for entry in entries[:]:
                commands = entry["hooks"]
                for item in commands[:]:
                    command = item.get("command", "")
                    if not any(mark in command for mark in project_layout.OLD_HOOK_MARKS):
                        continue
                    label = f"{event} #{commands.index(item) + 1}"
                    script = root / ".claude/hooks/block-dangerous-git.sh"
                    verified = (event == "PreToolUse" and entry.get("matcher") == "Bash"
                                and set(entry) == {"matcher", "hooks"}
                                and item == {"type": "command", "command": command}
                                and hashlib.sha256(command.encode()).hexdigest() == COMMAND
                                and not script.is_symlink() and not script.parent.is_symlink() and script.is_file()
                                and hashlib.sha256(script.read_bytes()).hexdigest() == SCRIPT)
                    if not verified:
                        notes.append(f"{label}: manual review: custom or unmatched behavior; retain")
                    elif not active:
                        notes.append(f"{label}: replacement required: install the Bash guard first")
                    else:
                        notes.append(f"{label}: verified redundant: active Bash guard; remove")
                        commands.remove(item)
                if not commands:
                    entries.remove(entry)
        if not notes or any("verified redundant" not in note for note in notes):
            return notes, None
        content = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
        return notes, content.replace("\n", "\r\n") if b"\r\n" in original else content
    except (ValueError, TypeError, AttributeError, KeyError, OSError):
        return ["manual review: malformed or unreadable hook settings"], None
