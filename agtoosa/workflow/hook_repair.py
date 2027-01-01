"""Classify legacy hooks by exact identity, never by executing workspace scripts."""
import hashlib
import json

from agtoosa.workflow import hook_guard, project_layout

# Every command in AgToosa-legacy 3f0ea7a template/.claude/settings.json, and hooks/block-dangerous-git.sh.
COMMAND = "9f627b51708092f21c794a9575f99ac6a94483427d7a5750c55ff6f241b62335"
SCRIPT = "d9e1606f803b040cb7c43f2e192e3ec4a786d20c1db3043df2c874659fa1f120"
ORIGINALS = {  # command -> the event and matcher it shipped with (None: the entry has no matcher)
    "384484ac8fe72c682fdd2ede6240438c1a199f26f73fbd467d13ed495a0f68b9": ("Stop", None),
    "883b73345353728134bf54d3bbe6294fc00f1cfe5393a00b974a9e2309bf9cbb": ("PreToolUse", "Bash"),
    COMMAND: ("PreToolUse", "Bash"),
    "bbc872279b8ddcae84293c1d5983b74b4c8cfaa06ce8617216d79de2bcff0f08": ("PostToolUse", "Write"),
}
SETTINGS = ".claude/settings.json"
CODEX = ".codex/hooks.json"
GUARD_MATCHERS = ("Bash", "Bash|Write|Edit|MultiEdit|NotebookEdit|WebFetch|WebSearch")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _is_old(item):
    command = item.get("command") if isinstance(item, dict) else None
    return isinstance(command, str) and not command.startswith(project_layout.OWN_HOOK) and any(
        mark in command for mark in project_layout.OLD_HOOK_MARKS)


def _original(event, entry, item):
    """The hash of an untouched template hook, or "" when anything about it differs."""
    digest = _sha(item["command"].encode("utf-8"))
    place = ORIGINALS.get(digest)
    keys = {"hooks"} if place and place[1] is None else {"matcher", "hooks"}
    same = (place == (event, entry.get("matcher")) and set(entry) == keys
            and item == {"type": "command", "command": item["command"]})
    return digest if same else ""


def _guard_active(settings):
    ours = {"type": "command", "command": hook_guard.PRE_TOOL_COMMAND}
    return not settings.get("disableAllHooks") and any(
        isinstance(entry, dict) and entry.get("matcher") in GUARD_MATCHERS and ours in (entry.get("hooks") or [])
        for entry in settings["hooks"].get("PreToolUse") or [])


def _known_script(root):
    script = root / ".claude/hooks/block-dangerous-git.sh"
    return (not script.is_symlink() and not script.parent.is_symlink() and script.is_file()
            and _sha(script.read_bytes()) == SCRIPT)


def _writer(text, settings):
    """A function that writes JSON in the style of ``text``, or None when no plain style reproduces it."""
    newline = "\r\n" if "\r\n" in text else "\n"
    ending = newline if text.endswith("\n") else ""
    for indent in (2, 4, "\t", None):
        for ascii_only in (False, True):
            def write(data, indent=indent, ascii_only=ascii_only):
                return json.dumps(data, indent=indent, ensure_ascii=ascii_only).replace("\n", newline) + ending
            if write(settings) == text:
                return write
    return None


def inspect(root):
    """``(removed, kept, content)``: what can go, what stays and why, and the new settings or None."""
    path = root / SETTINGS
    if not path.exists() and not path.is_symlink():
        return [], [], None
    if path.is_symlink() or path.parent.is_symlink():
        return [], [f"{SETTINGS}: linked settings are never edited"], None
    try:
        text = path.read_bytes().decode("utf-8")
        settings = json.loads(text)
        groups = settings.get("hooks", {})
        if not isinstance(groups, dict):
            raise TypeError
    except (ValueError, TypeError, AttributeError, OSError):
        return [], [f"{SETTINGS}: malformed or unreadable; check it by hand"], None
    write = _writer(text, settings)
    active = bool(groups) and _guard_active(settings)
    removed, kept = [], []
    for event, entries in list(groups.items()):
        if not isinstance(entries, list):
            kept.append(f"{event}: unreadable hook entry")
            continue
        number = 0
        for entry in entries[:]:
            commands = entry.get("hooks") if isinstance(entry, dict) else None
            if not isinstance(commands, list):
                kept.append(f"{event}: unreadable hook entry")
                continue
            # Decide first: removing one hook must not change what its neighbours look like.
            gone = []
            for item in commands:
                number += 1
                if not _is_old(item):
                    continue
                label, digest = f"{event} #{number}", _original(event, entry, item)
                if not digest:
                    kept.append(f"{label}: changed or custom hook")
                elif digest == COMMAND and not _known_script(root):
                    kept.append(f"{label}: its script was changed or is missing")
                elif digest == COMMAND and not active:
                    kept.append(f"{label}: needs the Agtoosa Bash guard first; run agtoosa onboard")
                else:
                    gone.append(item)
                    removed.append(f"{label}: original AgToosa hook")
            commands[:] = [item for item in commands if not any(item is old for old in gone)]
            if gone and not commands:
                entries.remove(entry)
        if not entries and number:
            del groups[event]
    if removed and kept and not write:
        # Rewriting would reformat the hooks that must stay exactly as they are.
        kept = [f"{note}; not removed, because the file's own formatting would change" for note in removed] + kept
        removed = []
    if not removed:
        return [], kept, None
    content = write(settings) if write else json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
    return removed, kept, content


def codex(root):
    """Old AgToosa hooks in Codex's own file. Report only: one of them holds a path of this machine."""
    path = root / CODEX
    if not path.is_file() or path.is_symlink() or path.parent.is_symlink():
        return []
    try:
        groups = json.loads(path.read_text(encoding="utf-8")).get("hooks", {})
        found = []
        for event, entries in groups.items():
            items = [item for entry in entries for item in entry.get("hooks", [])]
            found += [f"{CODEX} {event} #{n}: old AgToosa hook; remove it by hand"
                      for n, item in enumerate(items, 1) if _is_old(item)]
        return found
    except (ValueError, TypeError, AttributeError, OSError):
        return [f"{CODEX}: malformed or unreadable; check it by hand"]


def _codex_guard(root, item):
    """The template git guard as the legacy generator wrote it for Codex: this project's own absolute path."""
    wanted = f"echo \"$CLAUDE_TOOL_INPUT\" | bash '{root.resolve()}/.codex/hooks/block-dangerous-git.sh' 2>&1"
    return item.get("command") == wanted


def inspect_codex(root):
    """``(removed, kept, content)`` for ``.codex/hooks.json``, like ``inspect`` (DEV-408 AC-8).

    Only the three template notices go. The git guard stays: no AgToosa Codex guard replaces it.
    """
    path = root / CODEX
    if not path.exists() and not path.is_symlink():
        return [], [], None
    if path.is_symlink() or path.parent.is_symlink():
        return [], [f"{CODEX}: linked settings are never edited"], None
    try:
        text = path.read_bytes().decode("utf-8")
        settings = json.loads(text)
        groups = settings.get("hooks", {})
        if not isinstance(groups, dict):
            raise TypeError
    except (ValueError, TypeError, AttributeError, OSError):
        return [], [f"{CODEX}: malformed or unreadable; check it by hand"], None
    write = _writer(text, settings)
    removed, kept = [], []
    for event, entries in list(groups.items()):
        if not isinstance(entries, list):
            kept.append(f"{CODEX} {event}: unreadable hook entry")
            continue
        number = 0
        for entry in entries[:]:
            commands = entry.get("hooks") if isinstance(entry, dict) else None
            if not isinstance(commands, list):
                kept.append(f"{CODEX} {event}: unreadable hook entry")
                continue
            gone = []
            for item in commands:
                number += 1
                if not _is_old(item):
                    continue
                label = f"{CODEX} {event} #{number}"
                digest = _original(event, entry, item)
                if _codex_guard(root, item):
                    kept.append(f"{label}: git guard kept; it still blocks dangerous git commands in Codex")
                elif not digest or digest == COMMAND:
                    kept.append(f"{label}: changed or custom hook")
                else:
                    gone.append(item)
                    removed.append(f"{event} #{number}: original AgToosa hook")
            commands[:] = [item for item in commands if not any(item is old for old in gone)]
            if gone and not commands:
                entries.remove(entry)
        if not entries and number:
            del groups[event]
    if removed and kept and not write:
        kept = [f"{CODEX} {note}; not removed, because the file's own formatting would change" for note in removed] + kept
        removed = []
    if not removed:
        return [], kept, None
    content = write(settings) if write else json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
    return removed, kept, content
