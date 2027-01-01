"""Build scoped edits without modifying evidence or executing project code. Runs only with ``--convert-ids``."""
import json
import re

from agtoosa.core import criteria, evidence
from agtoosa.workflow import project_layout

STORY = re.compile(r"\bDEV-\d+[a-z]?\b")
GENERIC = re.compile(r"AC-?\d")  # every spec may use such an ID, so it means nothing without its story
SHORT = re.compile(r"(\s*(?:,|/|–|\.\.+|\band\b|\bto\b|&)\s*)(\d{2,})(?![A-Za-z0-9-]|_\w)")  # TRI-A-006, 010/011
TOKEN = re.compile(rf"(?<![A-Za-z0-9-])(?<!\w_){criteria.IDENT}(?![A-Za-z0-9-]|_\w)")  # also inside _italics_
TESTS = {".md", ".py", ".ts", ".js", ".rs", ".swift"}


class ConversionError(ValueError):
    """Everything that stops the conversion, as ``(path, problem)``."""

    def __init__(self, problems):
        super().__init__("; ".join(f"{path}: {text}" if path else text for path, text in problems))
        self.problems = problems


def mappings(text):
    rows, issues = criteria.parse(text)
    if issues:
        raise ValueError("; ".join(issues))
    used = {key for key, _, _ in rows}
    aliases = {}
    n = 1
    for key, _, _ in rows:
        if re.fullmatch(r"AC-\d+", key):
            continue
        while f"AC-{n}" in used:
            n += 1
        aliases[key] = f"AC-{n}"
        used.add(f"AC-{n}")
    return aliases


def _resolve(key, line, owner, maps, in_file):
    """The story whose criterion ``key`` is; None when it is nobody's; ValueError when that is unclear."""
    owners = {sid for sid, ids in maps.items() if key in ids}
    if not owners:
        return None
    local = owners & set(STORY.findall(line))
    if owner in owners:
        # A definition row or Requirements list is the spec's own, whatever its prose names.
        cell = line.lstrip().strip("|").split("|")[0].strip(" *\x60") if line.lstrip().startswith("|") else ""
        if cell == key or "Requirements:" in line or not local - {owner}:
            return owner
    elif len(owners) == 1 and not GENERIC.match(key):
        return next(iter(owners))
    if len(local) == 1:
        return next(iter(local))
    if GENERIC.match(key) and not local:
        named = owners & in_file
        if not named or owner:
            return None
        if in_file == named and len(named) == 1:
            return next(iter(named))
    raise ValueError(f"{key} is defined by {', '.join(sorted(owners))}; name one of them on the line")


def _line(line, maps, owner, in_file):
    """One converted line. Only a spec's own references stay bare; others say which story they mean."""
    out, at = "", 0
    for match in TOKEN.finditer(line):
        if match.start() < at:
            continue
        key = match[0]
        sid = _resolve(key, line, owner, maps, in_file)
        if not sid:
            continue
        out += line[at:match.start()]
        bare = sid == owner or in_file == {sid} or re.search(rf"\b{re.escape(sid)}[\s:]+$", out)
        name = "" if bare else f"{sid} "
        out, at = out + name + maps[sid][key], match.end()
        prefix, width = re.fullmatch(r"(.*?)(\d+)", key).groups()
        while (short := SHORT.match(line, at)) and len(short[2]) == len(width) and prefix + short[2] in maps[sid]:
            name = "" if sid == owner or in_file == {sid} else f"{sid} "
            out, at = out + short[1] + name + maps[sid][prefix + short[2]], short.end()
    return out + line[at:]


def _lines(text, markdown):
    """``(number, line, is example)`` for each line."""
    fence = ""
    for number, line in enumerate(text.splitlines(keepends=True), 1):
        mark = line.lstrip()[:3]
        if markdown and mark in ("~~~", "\x60\x60\x60") and (not fence or mark == fence):
            fence = "" if fence else mark
            yield number, line, True
        else:
            yield number, line, bool(fence)


def _rewrite(text, maps, owner=None, test=False, problems=None, path=""):
    """``text`` with converted references. Unclear ones go to ``problems``, or raise together."""
    found = [] if problems is None else problems
    in_file, result = set(STORY.findall(text)) | ({owner} if owner else set()), []
    for number, line, example in _lines(text, not test):
        if not example:
            try:
                line = _line(line, maps, owner, in_file)
            except ValueError as exc:
                found.append((f"{path}:{number}" if path else "", f"ambiguous criterion reference: {exc}"))
        result.append(line)
    if problems is None and found:
        raise ConversionError(found)
    return "".join(result)


def _specs(root, docs, check, tracked):
    texts, owners, maps, problems = {}, {}, {}, []
    for folder in (docs / "specs", docs / "archived"):
        for path in sorted(folder.glob("spec-DEV-*.md")):
            check(root, path)
            path = tracked(path)
            rel = path.relative_to(root).as_posix()
            text = path.read_bytes().decode("utf-8")
            sid = STORY.search(path.name)[0]
            if not re.search(r"(?im)^#+.*acceptance (criteria|gates|tests)", text):
                continue
            try:
                mapping = mappings(text)
            except ValueError as exc:
                problems.append((rel, str(exc)))
                continue
            if not mapping:
                continue
            if sid in maps:
                problems.append((rel, f"a second spec for {sid}"))
            elif (root / ".agtoosa/approvals" / f"{sid}.spec.json").exists():
                problems.append((rel, "signed spec; converting it would break the signature"))
            elif (root / ".agtoosa/criterion-aliases" / f"{sid}.json").exists():
                problems.append((rel, "already converted once; review its alias file first"))
            texts[path], owners[path], maps[sid] = text, sid, mapping
    return texts, owners, maps, problems


def edits(root, docs, check, prior=None):
    """``(changes, left)``: new text per file, and the old IDs that stay in source files."""
    names, _ = project_layout.text_files(root)
    same = {(s.st_dev, s.st_ino): path for path in names for s in [path.stat()]}

    def tracked(path):
        stat = path.stat()
        return same.get((stat.st_dev, stat.st_ino), path)  # the index may spell the folder differently

    texts, owners, maps, problems = _specs(root, docs, check, tracked)
    if not maps and not problems:
        return {}, []
    left = []
    for path in names:
        parts = path.relative_to(root).parts
        if path in texts:
            continue
        text = project_layout.read_text(path)
        if text is None or not any(any(key in ids for ids in maps.values()) for key in TOKEN.findall(text)):
            continue
        if path.suffix == ".md" or parts[0].lower() == "tests" and path.suffix in TESTS:
            check(root, path)
            texts[path] = text
        else:
            in_file = set(STORY.findall(text))
            for number, line in enumerate(text.splitlines(), 1):
                left += [{"path": path.relative_to(root).as_posix(), "line": number, "id": key}
                         for key in dict.fromkeys(TOKEN.findall(line)) if _ours(key, line, maps, in_file)]
    out = {}
    for path, text in texts.items():
        owner = owners.get(path)
        base = (prior or {}).get(path, text)
        updated = _rewrite(base, maps, owner, path.suffix != ".md", problems, path.relative_to(root).as_posix())
        if updated == base:
            continue
        out[path] = updated
        if owner:
            alias = root / ".agtoosa/criterion-aliases" / f"{owner}.json"
            check(root, alias)
            out[alias] = json.dumps(_alias(owner, maps[owner], text, updated), indent=2) + "\n"
    if problems:
        raise ConversionError(problems)
    return out, left


def _ours(key, line, maps, in_file):
    try:
        return bool(_resolve(key, line, None, maps, in_file))
    except ValueError:
        return True


def _alias(story, ids, before, after):
    """The saved mapping. ``lines`` holds what swapping the IDs back cannot rebuild, so evidence stays valid."""
    inverse = {new: old for old, new in ids.items()}
    lines = {}
    for old, new in zip(before.splitlines(), after.splitlines()):
        if criteria.REFERENCE.sub(lambda m: inverse.get(m[0], m[0]), new) != old:
            lines[evidence.open_task(new)] = evidence.open_task(old)
    return {"story": story, "ids": ids, "lines": lines, "before": evidence.spec_fingerprint(before),
            "after": evidence.spec_fingerprint(after)}
