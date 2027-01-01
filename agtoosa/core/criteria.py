"""Read acceptance criteria consistently, retaining line numbers for the graph."""
import re

IDENT = r"(?:AC-?\d+(?:\.\d+)*|(?!DEV-|EPIC-)[A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*-\d+)"
REFERENCE = re.compile(rf"(?<![\w-]){IDENT}(?![\w-])")
BULLET = re.compile(rf"^- (?:\[[ xX]\] )?\*{{0,2}}({IDENT})(?:\s+\([^)]+\))?\*{{0,2}}[:\s]\s*(.+)$")


def parse(text):
    rows, issues, seen = [], [], set()
    fence = ""
    section = False
    columns = None
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if line.startswith(("\x60\x60\x60", "~~~")):
            if not fence or line.startswith(fence):
                fence = "" if fence else line[:3]
            continue
        if fence:
            continue
        if line.startswith("#"):
            section = bool(re.search(r"\bacceptance (?:criteria|gates|tests|and evidence map)\b", line, re.I))
            columns = None
            continue
        bullet = BULLET.match(line)
        if bullet:
            key, body = bullet.groups()
            if not re.fullmatch(r"AC-?\d+(?:\.\d+)*", key):
                continue
        elif line.startswith("|") and section:
            cells = [v.strip().strip("*\x60 ") for v in re.split(r"(?<!\\)\|", line.strip("|"))]
            if not columns:
                labels = [v.casefold() for v in cells]
                ids = [i for i, v in enumerate(labels) if v in ("id", "ac", "ac id", "criterion id", "ac-id")]
                desc = [i for i, v in enumerate(labels) if v in ("criterion", "criteria", "ears", "description", "acceptance criterion", "acceptance criteria", "requirement", "condition", "gate")]
                if not ids and "criterion" in labels and "required behavior" in labels:
                    columns = labels.index("criterion"), labels.index("required behavior")
                elif ids and desc:
                    columns = ids[0], desc[0]
                elif ids:
                    issues.append(f"unrecognised acceptance table at line {number}")
                continue
            if all(re.fullmatch(r":?-+:?", v) for v in cells):
                continue
            if len(cells) <= max(columns):
                issues.append(f"malformed criterion at line {number}")
                continue
            key, body = (cells[i] for i in columns)
            body = body.replace(r"\|", "|")
        else:
            columns = None
            continue
        if not REFERENCE.fullmatch(key) or not body.strip():
            issues.append(f"malformed criterion at line {number}")
        elif key in seen:
            issues.append(f"duplicate criterion {key} at line {number}")
        else:
            rows.append((key, body.strip(), number))
            seen.add(key)
    return rows, issues


def pairs(text):
    return [(key, body) for key, body, _ in parse(text)[0]]
