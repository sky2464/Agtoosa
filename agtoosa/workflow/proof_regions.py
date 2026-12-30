"""Test code of a Rust or Swift file, found from the text alone (DEV-342).

Only citations inside test code count as proof, so a comment beside production code
that names a criterion cannot pose as one. The scanner reads each character once and
needs no tree-sitter grammar.
"""

import re
from typing import List, Optional, Set, Tuple

PROOF_SUFFIXES = (".rs", ".swift")

_RUST_ATTR = re.compile(r"#\[\s*(?:cfg\s*\(\s*test\s*\)|test|(?:[A-Za-z_]\w*\s*::\s*)+test(?:\s*\([^\]]*\))?)\s*\]")
_SWIFT_START = re.compile(r"@Test\b|\bfunc\s+test\w*")
_RUST_FN = re.compile(r"\bfn\s+([A-Za-z_]\w*)")
_SWIFT_FN = re.compile(r"\bfunc\s+([A-Za-z_]\w*)")


def is_proof_source(path: str) -> bool:
    return path.endswith(PROOF_SUFFIXES)


def code_mask(text: str, swift: bool = False) -> bytearray:
    """1 where a character is code, 0 inside comments, strings and character literals."""
    n = len(text)
    mask = bytearray(b"\x01") * n
    i = 0
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        start = i
        if c == "/" and nxt == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif c == "/" and nxt == "*":
            depth, i = 1, i + 2
            while i < n and depth:
                if text.startswith("/*", i):
                    depth, i = depth + 1, i + 2
                elif text.startswith("*/", i):
                    depth, i = depth - 1, i + 2
                else:
                    i += 1
        elif not swift and c == "r" and re.match(r'r#*"', text[i:i + 300]) and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            hashes = len(re.match(r'r(#*)"', text[i:i + 300]).group(1))
            end = text.find('"' + "#" * hashes, i + 2 + hashes)
            i = n if end < 0 else end + 1 + hashes
        elif swift and c == "#" and re.match(r'#+"', text[i:i + 300]):
            hashes = len(re.match(r'(#+)"', text[i:i + 300]).group(1))
            triple = text.startswith('"""', i + hashes)
            close = ('"""' if triple else '"') + "#" * hashes
            end = text.find(close, i + hashes + (3 if triple else 1))
            i = n if end < 0 else end + len(close)
        elif swift and text.startswith('"""', i):
            end = text.find('"""', i + 3)
            i = n if end < 0 else end + 3
        elif c == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
            i += 1
        elif not swift and c == "'":
            if nxt == "\\":
                end = text.find("'", i + 3)
                i = n if end < 0 else end + 1
            elif i + 2 < n and text[i + 2] == "'":
                i += 3
            else:
                i += 1  # a lifetime such as 'a
                continue
        else:
            i += 1
            continue
        i = min(i, n)
        mask[start:i] = b"\x00" * (i - start)
    return mask


def _block_end(text: str, mask: bytearray, pos: int) -> int:
    """End of the item that starts at ``pos``: its matching brace, a ``;`` first, or the end of file."""
    n, depth, i = len(text), 0, pos
    while i < n:
        if mask[i]:
            c = text[i]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth <= 0:
                    return i + 1
            elif c == ";" and depth == 0:
                return i + 1
        i += 1
    return n  # an unclosed brace runs to the end of the file


def _comments_above(text: str, pos: int) -> int:
    """Start of the comment and attribute lines directly above ``pos``."""
    line_start = text.rfind("\n", 0, pos) + 1
    start = line_start
    while start > 0:
        prev_start = text.rfind("\n", 0, start - 1) + 1
        line = text[prev_start:start - 1].strip()
        if line.startswith(("//", "/*", "*", "#[", "@")) or line.endswith("*/"):
            start = prev_start
        else:
            break
    return start


def test_spans(path: str, text: str) -> List[Tuple[int, int]]:
    """Merged (start, end) spans of test code, with the comments directly above each test."""
    swift = path.endswith(".swift")
    mask = code_mask(text, swift)
    starts = _SWIFT_START if swift else _RUST_ATTR
    spans = []
    for m in starts.finditer(text):
        if not mask[m.start()]:
            continue
        spans.append((_comments_above(text, m.start()), _block_end(text, mask, m.end())))
    merged: List[Tuple[int, int]] = []
    for s, e in sorted(spans):
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(e, merged[-1][1]))
        else:
            merged.append((s, e))
    return merged


def test_code(path: str, text: str) -> str:
    """Only the test code of a Rust or Swift file; other files are returned whole."""
    if not is_proof_source(path):
        return text
    return "\n".join(text[s:e] for s, e in test_spans(path, text))


def test_names(path: str, text: str) -> Set[str]:
    """Names of the functions defined inside test code, for matching JUnit reports."""
    pattern = _SWIFT_FN if path.endswith(".swift") else _RUST_FN
    return set(pattern.findall(test_code(path, text)))


def last_name(dotted: Optional[str]) -> str:
    """``tests::adds_two`` or ``testAdd()`` -> the bare function name."""
    name = re.split(r"::|\.|/", (dotted or "").strip())[-1]
    return name.split("(", 1)[0].strip()
