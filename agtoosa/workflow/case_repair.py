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


def plan(root):
    pairs = project_layout.wrong_case(root) if (root / ".git").exists() else []
    if not pairs:
        return [], {}
    names = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"], timeout=20).decode().split("\0")[:-1]
    final = {}
    for name in names:
        target = translate(name, pairs)
        if target.casefold() in final and target.lower().startswith("docs/"):
            raise ValueError(f"case collision: {target}")
        final[target.casefold()] = target
    for i, (old, new) in enumerate(pairs):
        prior = [(b, a) for a, b in reversed(pairs[:i])]
        original = root / translate(old, prior)
        target = root / translate(new, prior)
        if (original.is_symlink() or target.is_symlink() or not original.is_dir()
                or (target.exists() and not original.samefile(target))
                or (target.parent / (target.name + "-rename")).exists()):
            raise ValueError(f"case collision or unavailable folder: {old}")
    edits = {}
    for name in names:
        path = root / name
        if path.suffix.lower() != ".md" or not path.is_file() or "legacy" in path.parts:
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"unsafe link source: {name}")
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
                    raise ValueError(f"unresolved local link in {name}: {ref}")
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
