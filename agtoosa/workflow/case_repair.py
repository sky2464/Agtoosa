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


def references(root, pairs, edits=None, ignored=()):
    """``(found, skipped)``: lines that still name a renamed folder after ``edits``: config and source first, then documents,
    and files outside docs/ before those inside.

    ``skipped`` counts files that are binary or too big to read. Nothing here is ever edited.
    """
    if not pairs:
        return [], 0
    olds = "|".join(re.escape(old) for old, _ in pairs)
    # A path starts at a word edge, after ./ or ../, after a variable, or after the branch in a GitHub address.
    named = re.compile(rf"(?:(?<![\w./$}}-])(?:\$\{{?\w+\}}?/|/|(?:\.\.?/)+)?|/(?:blob|tree|raw)/[^/\s]+/)((?:{olds})/[\w./-]*)")
    files, skipped = project_layout.text_files(root)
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
        for number, line in enumerate(text.splitlines(), 1):
            found += [{"path": name, "line": number, "old": old.rstrip(".")} for old in dict.fromkeys(named.findall(line))]
    return sorted(found, key=lambda ref: (ref["path"].lower().endswith(".md"), ref["path"].lower().startswith("docs/"), ref["path"], ref["line"])), skipped
