"""Build scoped edits without modifying evidence or executing project code."""
import json
import re

from agtoosa.core import criteria, evidence

STORY = re.compile(r"\bDEV-\d+[a-z]?\b")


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


def _rewrite(text, maps, owner=None, test=False):
    result = []
    stories = set(STORY.findall(text))
    fence = False
    for line in text.splitlines(keepends=True):
        if not test and line.lstrip().startswith(("~~~", "\x60\x60\x60")):
            fence = not fence
        if fence:
            result.append(line)
            continue
        local = set(STORY.findall(line))
        # A definition or Requirements list belongs to the enclosing spec, even
        # when its prose refers to several downstream stories.
        scope = {owner} if owner else local or stories
        def replace(match):
            key = match[0]
            if not any(key in maps.get(sid, {}) for sid in scope):
                return key
            if len(scope) != 1 or (owner and any(
                    key in maps.get(sid, {}) for sid in local if sid != owner)
                    and not line.lstrip().startswith("|") and "Requirements:" not in line):
                raise ValueError(f"ambiguous criterion reference {key}")
            return maps[next(iter(scope))].get(key, key)
        result.append(criteria.REFERENCE.sub(replace, line))
    return "".join(result)


def edits(root, docs, check, prior=None):
    files, owners, maps = {}, {}, {}
    for folder in (docs / "specs", docs / "archived"):
        for path in sorted(folder.glob("spec-DEV-*.md")):
            check(root, path)
            text = path.read_bytes().decode("utf-8")
            match = STORY.search(path.name)
            if not match:
                continue
            sid = match[0]
            if not re.search(r"(?im)^#+.*acceptance (criteria|gates|tests)", text):
                continue
            mapping = mappings(text)
            if not mapping:
                continue
            if sid in maps or (root / ".agtoosa/approvals" / f"{sid}.spec.json").exists():
                raise ValueError(f"{sid}: duplicate or signed spec; review or use --keep-legacy-ids")
            files[path], owners[path], maps[sid] = text, sid, mapping
    if not maps:
        return {}
    for base in (docs, root / "tests"):
        check(root, base)
        for path in sorted(base.rglob("*")):
            if path.suffix not in {".md", ".py", ".ts", ".js", ".rs", ".swift"} or not path.is_file():
                continue
            if {"legacy", "archive", "fixtures"} & set(path.relative_to(base).parts):
                continue
            check(root, path)
            if path not in files:
                text = path.read_bytes().decode("utf-8")
                if any(sid in text for sid in maps):
                    files[path] = text
    out = {}
    for path, text in files.items():
        owner = owners.get(path)
        base_text = (prior or {}).get(path, text)
        updated = _rewrite(base_text, maps, owner, path.suffix != ".md")
        if updated == base_text:
            continue
        if not owner and path.name.startswith("spec-"):
            raise ValueError(f"cross-spec references require review: {path.name}")
        out[path] = updated
        if owner:
            alias = root / ".agtoosa/criterion-aliases" / f"{owner}.json"
            check(root, alias)
            if alias.exists():
                raise ValueError(f"existing alias map for {owner}; review before converting")
            record = {"story": owner, "ids": maps[owner], "before": evidence.spec_fingerprint(text),
                      "after": evidence.spec_fingerprint(updated)}
            out[alias] = json.dumps(record, indent=2) + "\n"
    return out
