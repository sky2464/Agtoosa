"""Plan tracked path casing fixes without relying on the filesystem's case rules."""
import posixpath
import re
import subprocess

from agtoosa.workflow import project_layout


def translate(name, pairs):
    for old, new in pairs:
        if name == old or name.startswith(old + "/"):
            name = new + name[len(old):]
    return name


def rename(root, old, new):
    temp = new + "-rename"
    if (root / temp).exists():
        raise ValueError(f"temporary path occupied: {temp}")
    def move(src, dst):
        subprocess.run(["git", "-C", str(root), "mv", "--", src, dst], check=True, capture_output=True)
    move(old, temp)
    try:
        move(temp, new)
    except Exception:
        move(temp, old)
        raise


def plan(root, problems=None):
    """``(renames, new text per file)``. Problems go to ``problems`` as ``(path, problem)``; without a list, the first one raises."""
    def fail(path, text):
        if problems is None:
            raise ValueError(f"{path}: {text}")
        problems.append((path, text))

    pairs = project_layout.wrong_case(root) if (root / ".git").exists() else []
    if not pairs:
        return [], {}
    names = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"], timeout=20).decode().split("\0")[:-1]
    final = {}
    for name in names:
        target = translate(name, pairs)
        if target.casefold() in final and target.lower().startswith("docs/"):
            fail(name, f"case collision: {final[target.casefold()]} is already in Git")
            continue
        final[target.casefold()] = target
    for i, (old, new) in enumerate(pairs):
        prior = [(b, a) for a, b in reversed(pairs[:i])]
        original = root / translate(old, prior)
        target = root / translate(new, prior)
        if (original.is_symlink() or target.is_symlink() or not original.is_dir()
                or (target.exists() and not original.samefile(target))
                or (target.parent / (target.name + "-rename")).exists()):
            fail(old, f"case collision or unavailable folder; {new} or {new}-rename is in the way")
    edits = {}
    for name in names:
        path = root / name
        if path.suffix.lower() != ".md" or not path.is_file() or "legacy" in path.parts:
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            fail(name, "unsafe link source: it leaves the workspace or is itself a link")
            continue
        text = path.read_bytes().decode("utf-8")
        def link(match):
            url = match[1]
            if re.match(r"(?:[a-zA-Z]+:|/|#)", url):
                return match[0]
            ref, sep, fragment = url.partition("#")
            joined = posixpath.normpath(posixpath.join(posixpath.dirname(name), ref))
            if joined.lower().split("/")[0] != "docs":
                return match[0]
            target = final.get(joined.casefold())
            if not target:
                if translate(joined, pairs) != joined:
                    fail(name, f"unresolved local link: {ref}")
                return match[0]
            base = posixpath.dirname(translate(name, pairs)) or "."
            result = posixpath.relpath(target, base)
            return "](" + result + sep + fragment + ")"
        output, fenced = [], False
        for line in text.splitlines(keepends=True):
            if line.lstrip().startswith(("~~~", "\x60\x60\x60")):
                fenced = not fenced
            if not fenced and "\x60" not in line:
                line = re.sub(r"\]\(([^)\s]+)\)", link, line)
            output.append(line)
        if "".join(output) != text:
            edits[path] = "".join(output)
    return pairs, edits


HISTORY = ("reports/", "docs/archive/", "docs/legacy/", "docs/archived/")
_VERSION_HEADING = re.compile(r"^##\s+\[?v?\d")
CODE, DOCUMENT, HISTORY_KIND, BROKEN, FALLBACK = "code", "document", "history", "broken", "fallback"


def spellings(pairs):
    """Every way a renamed folder may be written: its name when the rename ran, and each earlier one (DEV-408 AC-3)."""
    out = []
    for i, (old, _) in enumerate(pairs):
        prior = [(b, a) for a, b in reversed(pairs[:i])]
        for name in (old, translate(old, prior)):
            if name not in out:
                out.append(name)
    return sorted(out, key=len, reverse=True)


def _history_lines(name, text):
    """Lines of ``text`` that are history: every line of an archive or report, and old CHANGELOG sections."""
    if translate(name, []).lower().startswith(HISTORY):
        return None  # the whole file
    if posixpath.basename(name).lower() != "changelog.md":
        return set()
    seen, out = 0, set()
    for number, line in enumerate(text.splitlines(), 1):
        if _VERSION_HEADING.match(line):
            seen += 1
        if seen >= 2:
            out.add(number)
    return out


def _resolve(new, finals, by_name):
    """``(path, moved)``: ``new`` when something tracked is there, the one tracked file with that name, or None."""
    bare = new.rstrip("/")
    if not bare or any(f == bare or f.startswith(bare) for f in finals):
        return new, False
    base = posixpath.basename(bare)
    if "." not in base:  # a name the code completes, such as Docs/AgToosa_TestPlan-: its folder must exist
        folder = posixpath.dirname(bare)
        return (new, False) if folder and any(f.startswith(folder + "/") for f in finals) else (None, False)
    found = by_name.get(base, [])
    return (found[0], True) if len(found) == 1 else (None, False)


def references(root, pairs, edits=None, ignored=()):
    """``(found, skipped)``: lines that still name a renamed folder after ``edits``: config and source first, then documents,
    and files outside docs/ before those inside.

    Each entry has the final path ``new`` and a ``kind`` (DEV-408): ``code`` and ``document`` can be rewritten, ``history``
    is a record of the past, ``fallback`` is a line that names the old and the new spelling on purpose, and ``broken``
    already pointed to a file that is not there. ``skipped`` counts files that are binary or too big to read.
    Nothing here is ever edited; ``rewrite`` returns new texts.
    """
    if not pairs:
        return [], 0
    olds = "|".join(re.escape(old) for old in spellings(pairs))
    # A path starts at a word edge, after ./ or ../, after a variable, or after the branch in a GitHub address.
    named = re.compile(rf"(?:(?<![\w./$}}-])(?:\$\{{?\w+\}}?/|/|(?:\.\.?/)+)?|/(?:blob|tree|raw)/[^/\s]+/)((?:{olds})/[\w./-]*)")
    files, skipped = project_layout.text_files(root)
    finals = {translate(p.relative_to(root).as_posix(), pairs) for p in files}
    by_name = {}
    for final in finals:
        by_name.setdefault(posixpath.basename(final), []).append(final)
    found = []
    for path in files:
        name = path.relative_to(root).as_posix()
        if name in ignored:
            continue
        text = (edits or {}).get(path)
        if text is None:
            text = project_layout.read_text(path)
        if text is None:
            skipped += 1
            continue
        history = _history_lines(translate(name, pairs), text)
        document = name.lower().endswith(".md")
        for number, line in enumerate(text.splitlines(), 1):
            hits = list(dict.fromkeys(old.rstrip(".") for old in named.findall(line)))
            if not hits:
                continue
            finals_here = {}
            for old in hits:
                finals_here.setdefault(translate(old, pairs), []).append(old)
            reported = set()
            for old in hits:
                new = translate(old, pairs)
                entry = {"path": name, "line": number, "old": old, "new": new}
                if history is None or number in history:
                    entry["kind"] = HISTORY_KIND
                elif len(finals_here[new]) > 1 or new in line:
                    if new in reported:
                        continue  # a fallback is listed once
                    reported.add(new)
                    entry["kind"] = FALLBACK
                else:
                    target, moved = _resolve(new, finals, by_name)
                    if target is None:
                        entry["kind"] = BROKEN
                    else:
                        entry["kind"] = DOCUMENT if document else CODE
                        if moved:
                            entry["new"], entry["moved"] = target, True
                found.append(entry)
    return sorted(found, key=lambda ref: (ref["path"].lower().endswith(".md"), ref["path"].lower().startswith("docs/"), ref["path"], ref["line"])), skipped


def rewrite(root, refs, edits=None):
    """New text for each non-Markdown file whose ``code`` references can be rewritten. Changes nothing (DEV-408 AC-5)."""
    by_file = {}
    for ref in refs:
        if ref["kind"] == CODE:
            by_file.setdefault(ref["path"], {}).setdefault(ref["line"], []).append(ref)
    out = {}
    for name, lines in by_file.items():
        path = root / name
        text = (edits or {}).get(path)
        if text is None:
            text = project_layout.read_text(path)
        if text is None:
            continue
        parts = text.splitlines(keepends=True)
        for number, refs_here in lines.items():
            line = parts[number - 1]
            for ref in sorted(refs_here, key=lambda r: len(r["old"]), reverse=True):
                line = re.sub(rf"(?<![\w-]){re.escape(ref['old'])}(?![\w-])", lambda _m, n=ref["new"]: n, line)
            parts[number - 1] = line
        new = "".join(parts)
        if new != text:
            out[path] = new
    return out
