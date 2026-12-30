"""Test code of a Rust or Swift file, found from the text alone (DEV-342).

Only citations inside test code count as proof, so a comment beside production code
that names a criterion cannot pose as one. ``mask_text`` blanks comments and strings in
one pass, and ``read_tests`` walks what is left once. No tree-sitter grammar is needed.
"""

from __future__ import annotations

import re
from typing import Dict, List, NamedTuple, Optional, Set, Tuple

PROOF_SUFFIXES = (".rs", ".swift")
COMMENT, HIDDEN = "\x01", "\x02"  # what a masked comment and a masked string or literal look like

_NESTED = re.compile(r"/\*|\*/")
_RUST_SKIP = re.compile(
    r"//[^\n]*|/\*|(?<!\w)[bc]?r(?P<hashes>#*)\"|\""
    r"|'(?:\\(?:u\{[^}\n]*\}|x[0-9a-fA-F]{2}|.)|[^\\'\n])'")
_RUST_STRING = re.compile(r"[^\"\\]*(?:\\.[^\"\\]*)*\"", re.DOTALL)
_SWIFT_SKIP = re.compile(r"//[^\n]*|/\*|(?<!#)(?P<hashes>#*)(?P<quote>\"\"\"|\")|(?<!#)(?P<regex>#+)/|`[^`\n]*`|/(?![\s/*),])|[()]")
_BARE_REGEX = re.compile(r"/(?:[^/\\\n]|\\.)+/")

_RUST_TOKEN = re.compile(r"(?P<attr>#!?\[)|\bfn\s+(?:r#)?(?P<fn>\w+)|\bmod\s+(?:r#)?(?P<scope>\w+)|[{};(\[]")
_SWIFT_TOKEN = re.compile(
    r"@(?P<attr>[\w.]+)|\bfunc\s+(?P<fn>`[^`]*`|\w+)"
    r"|\b(?P<kind>class|struct|enum|actor|extension)\s+(?!func\b|var\b|let\b|subscript\b)(?P<scope>`[^`]*`|[\w.]+)"
    r"|\b(?P<other>var|let|case|typealias|import|init|deinit|subscript|associatedtype|macro|return)\b|[{};(\[]")
_BRACKETS = re.compile(r"[()\[\]{}]")
_RUST_TEST = re.compile(r"(?:\w+\s*::\s*)*test\s*(?:\(.*)?", re.DOTALL)
_NOT_A_METHOD = re.compile(r"\b(?:static|class|private|fileprivate)\b")
_XCTEST = re.compile(r"\bimport\s+(?:\w+\s+)?XCT\w*|\bXCTestCase\b")

Case = Tuple[Tuple[str, ...], str]  # (enclosing modules or types, function name)


class FileTests(NamedTuple):
    spans: List[Tuple[int, int]]
    cases: List[Case]


def is_proof_source(path: str) -> bool:
    return path.endswith(PROOF_SUFFIXES)


def in_test_folder(path: str) -> bool:
    """Rust under any ``tests/``; Swift under ``Tests/`` or a folder whose name ends in ``Tests``."""
    folders = path.split("/")[:-1]
    if path.endswith(".swift"):
        return any(f.endswith("Tests") for f in folders)
    return path.endswith(".rs") and "tests" in folders


# --- masking ---------------------------------------------------------------------------------------

def _comment_end(text: str, pos: int) -> int:
    """End of the block comment that opens at ``pos``; Rust and Swift both nest them."""
    depth = 0
    for m in _NESTED.finditer(text, pos):
        depth += 1 if m.group() == "/*" else -1
        if depth == 0:
            return m.end()
    return len(text)


def _after(text: str, closing: str, pos: int) -> int:
    end = text.find(closing, pos)
    return len(text) if end < 0 else end + len(closing)


def _mask_rust(text: str) -> str:
    out: List[str] = []
    pos = 0
    while m := _RUST_SKIP.search(text, pos):
        out.append(text[pos:m.start()])
        token, pos, fill = m.group(), m.end(), HIDDEN
        if token.startswith("/"):
            fill = COMMENT
            pos = _comment_end(text, m.start()) if token == "/*" else pos
        elif token == '"':
            closed = _RUST_STRING.match(text, pos)
            pos = closed.end() if closed else len(text)
        elif token.endswith('"'):
            pos = _after(text, '"' + m.group("hashes"), pos)
        out.append(fill * (pos - m.start()))
    out.append(text[pos:])
    return "".join(out)


def _is_bare_regex(text: str, pos: int) -> Optional[int]:
    """End of a Swift ``/regex/`` that opens at ``pos``, or None when the slash is an operator."""
    before = text[max(0, pos - 80):pos].rstrip()
    if before and before[-1] not in "(,=:[{!&|?;":
        return None
    m = _BARE_REGEX.match(text, pos)
    return m.end() if m else None


def _mask_swift(text: str) -> str:
    """Strings can hold code, ``"\\(names["a"] ?? "}")"``, so open strings and interpolations are kept on a list."""
    out: List[str] = []
    open_: List[Tuple[str, int]] = []  # ("code", open parentheses) or (closing quotes, number of #)
    pos, n = 0, len(text)

    def put(until: int, fill: str = HIDDEN) -> None:
        nonlocal pos
        out.append(fill * (until - pos))
        pos = until

    while pos < n:
        if open_ and open_[-1][0] != "code":
            quote, count = open_[-1]
            hashes = "#" * count
            stop = "" if quote.startswith('"""') else r"|\n"  # a one-line string never runs past its line
            m = re.compile(rf"\\{hashes}\(|\\{hashes}[^\n]|{quote}{hashes}{stop}").search(text, pos)
            if not m:
                put(n)
            elif m.group() == f"\\{hashes}(":
                put(m.end())
                open_.append(("code", 1))
            else:
                put(m.end())
                if not m.group().startswith("\\"):
                    open_.pop()
            continue
        m = _SWIFT_SKIP.search(text, pos)
        if not m:
            break
        if open_:
            put(m.start())
        else:
            out.append(text[pos:m.start()])
            pos = m.start()
        token = m.group()
        if token.startswith("//"):
            put(m.end(), COMMENT)
        elif token == "/*":
            put(_comment_end(text, pos), COMMENT)
        elif m.group("quote"):
            put(m.end())
            open_.append((m.group("quote"), len(m.group("hashes"))))
        elif m.group("regex"):
            put(_after(text, "/" + m.group("regex"), m.end()))
        elif token.startswith("`"):
            out.append("`" + HIDDEN * (len(token) - 2) + "`")
            pos = m.end()
        elif token == "/":
            end = _is_bare_regex(text, pos)
            if end or open_:
                put(end or m.end())
            else:
                out.append(token)
                pos = m.end()
        elif open_:
            depth = open_.pop()[1] + (1 if token == "(" else -1)
            if depth:
                open_.append(("code", depth))
            put(m.end())
        else:
            out.append(token)
            pos = m.end()
    out.append(HIDDEN * (n - pos) if open_ else text[pos:])
    return "".join(out)


def mask_text(text: str, swift: bool = False) -> str:
    """The same text and length with comments and strings blanked, so every brace left is code."""
    return _mask_swift(text) if swift else _mask_rust(text)


# --- finding tests ---------------------------------------------------------------------------------

def _bracket_end(mask: str, pos: int) -> int:
    """End of the bracket pair that opens at ``pos``."""
    depth = 0
    for m in _BRACKETS.finditer(mask, pos):
        depth += 1 if m.group() in "([{" else -1
        if depth == 0:
            return m.end()
    return len(mask)


def _with_comments_above(mask: str, pos: int, floor: int) -> int:
    """Start of the comment lines directly above the item at ``pos``. ``floor`` is the end of the code before it."""
    start = max(mask.rfind("\n", floor, pos) + 1, floor)
    while start > floor:
        above = max(mask.rfind("\n", floor, start - 1) + 1, floor)
        shares_line = above == floor and floor > 0 and mask[floor - 1] != "\n"
        line = mask[above:start - 1].strip()
        if shares_line or not line or line.strip(COMMENT + " \t"):
            break
        start = above
    return start


def _cfg_test(attr: str) -> bool:
    """``cfg(test)`` or ``cfg(all(test, ...))``: code that only exists in a test build."""
    flat = re.sub(r"\s", "", attr)
    if flat == "cfg(test)":
        return True
    if not flat.startswith("cfg(all("):
        return False
    top, depth = "", 0
    for c in flat[len("cfg(all("):]:
        depth += (c == "(") - (c == ")")
        if depth < 0:
            break
        top += c if depth == 0 else ""
    return "test" in top.split(",")


def read_tests(path: str, text: str) -> FileTests:
    """Where the test code of a Rust or Swift file is, and which test functions it holds."""
    swift = path.endswith(".swift")
    mask = mask_text(text, swift)
    methods_count = swift and (in_test_folder(path) or bool(_XCTEST.search(mask)))
    token = _SWIFT_TOKEN if swift else _RUST_TOKEN
    spans: List[Tuple[int, int]] = []
    cases: List[Case] = []
    # One entry per open brace: (module or type name, its kind, start of its test code or None)
    blocks: List[Tuple[str, str, Optional[int]]] = []
    scope: List[str] = []  # names of the open blocks that have one
    inside = 0  # how many open blocks are test code
    attrs: List[Tuple[int, str]] = []
    item: Optional[Tuple[str, str, Optional[int]]] = None  # declared, waiting for its opening brace
    floor = pos = 0
    while m := token.search(mask, pos):
        pos = m.end()
        word, start = m.group(), attrs[0][0] if attrs else m.start()
        if m.group("attr"):
            if swift:
                pos = _bracket_end(mask, pos) if mask.startswith("(", pos) else pos
                attrs.append((m.start(), m.group("attr")))
                continue
            pos = _bracket_end(mask, pos - 1)
            body = mask[m.end():pos - 1].strip()
            if word == "#[":
                attrs.append((m.start(), body))
            elif not blocks and _cfg_test(body):
                spans.append((0, len(text)))  # #![cfg(test)]: the whole file is a test module
                inside += 1
        elif m.group("fn"):
            name = text[m.start("fn"):m.end("fn")].strip("`")
            if swift:
                is_test = any(a.split(".")[-1] == "Test" for _, a in attrs)
                if not is_test and methods_count and name.startswith("test") and blocks and blocks[-1][1] in ("class", "extension"):
                    after = re.compile(r"\s*\(").match(mask, pos)
                    empty = after and not mask[after.end():_bracket_end(mask, after.end() - 1) - 1].strip(COMMENT + " \t\r\n")
                    is_test = bool(empty) and not _NOT_A_METHOD.search(mask[max(floor, m.start() - 80):m.start()].rpartition("\n")[2])
                known = is_test
            else:
                is_test = any(_RUST_TEST.fullmatch(a) for _, a in attrs)
                known = is_test or bool(attrs and inside)  # #[rstest] and similar, inside a test module
            if known:
                cases.append((tuple(".".join(scope).split(".")) if scope else (), name))
            item = ("", "", _with_comments_above(mask, start, floor) if is_test else None)
            attrs = []
        elif m.group("scope"):
            is_test = not swift and any(_cfg_test(a) for _, a in attrs)
            item = (text[m.start("scope"):m.end("scope")].strip("`"), m.group("kind") if swift else "mod",
                    _with_comments_above(mask, start, floor) if is_test else None)
            attrs = []
        elif word in "([":
            pos = _bracket_end(mask, m.start()) if item else pos
        elif word == "{":
            blocks.append(item or ("", "", None))
            scope += [blocks[-1][0]] if blocks[-1][1] else []
            inside += blocks[-1][2] is not None
            item, attrs, floor = None, [], pos
        elif word == "}":
            closed = blocks.pop() if blocks else ("", "", None)
            if closed[1]:
                scope.pop()
            if closed[2] is not None:
                spans.append((closed[2], pos))
                inside -= 1
            item, attrs, floor = None, [], pos
        else:  # ';' or a Swift declaration that cannot be a test
            item, attrs = None, []
            floor = pos if word == ";" else floor
    spans += [(b[2], len(text)) for b in blocks if b[2] is not None]  # an unclosed brace runs to the end of the file
    merged: List[Tuple[int, int]] = []
    for s, e in sorted(spans):
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(e, merged[-1][1]))
        else:
            merged.append((s, e))
    return FileTests(merged, cases)


def test_code(path: str, text: str) -> str:
    """Only the test code of a Rust or Swift file; other files are returned whole."""
    if not is_proof_source(path):
        return text
    return "\n".join(text[s:e] for s, e in read_tests(path, text).spans)


# --- matching a failed test from a JUnit report ----------------------------------------------------

def _rust_place(inside: str, target: str) -> Tuple[Tuple[str, ...], bool]:
    """Module path of a Rust file in its crate, and whether it belongs to an integration test."""
    parts = inside[:-len(".rs")].split("/")
    top = next((i for i in range(len(parts) - 1, -1, -1) if parts[i] == "src"), None)
    if top is None:
        top = parts.index("tests") if "tests" in parts[:-1] else -1
    integration = top >= 0 and parts[top] == "tests"
    parts = parts[top + 1:]
    if integration:
        parts = parts[1:] if parts[0] == target else parts
    elif parts[0] == "bin":
        parts = parts[2:]
    if parts and parts[-1] in ("lib", "main", "mod"):
        parts = parts[:-1]
    return tuple(parts), integration


def _rust_files(classname: str, name: str, cases: Dict[str, List[Case]], crates: Dict[str, Tuple[str, str]]) -> Set[str]:
    """cargo nextest: ``classname`` is ``crate`` or ``crate::target``, ``name`` is ``module::tests::adds``."""
    crate, _, target = classname.partition("::")
    wanted = tuple(name.split("::"))
    exact: Dict[str, bool] = {}
    loose: Set[str] = set()
    for path, found in cases.items():
        owner, inside = crates.get(path, (crate, path))
        if not path.endswith(".rs") or owner != crate:
            continue
        modules, integration = _rust_place(inside, target)
        for scope, fn in found:
            tail = (*scope, fn)
            if wanted[:len(modules) + len(tail)] == modules + tail:
                exact[path] = integration
            elif any(wanted[k:k + len(tail)] == tail for k in range(len(wanted) - len(tail) + 1)):
                loose.add(path)  # a module moved with #[path]
    is_integration = bool(target) and "/" not in target
    return {p for p, kind in exact.items() if kind == is_integration} or set(exact) or loose


def _swift_files(classname: str, name: str, cases: Dict[str, List[Case]]) -> Set[str]:
    """swift test: ``classname`` is ``Module.Type``, or ``Module`` for a free ``@Test`` function."""
    module, *types = classname.split(".")
    fn = name.split("(", 1)[0].strip().strip("`")
    exact: Set[str] = set()
    loose: Set[str] = set()
    for path, found in cases.items():
        if not path.endswith(".swift"):
            continue
        in_module = module in [re.sub(r"\W", "_", part) for part in path.split("/")[:-1]]
        for scope, case in found:
            if case == fn and list(scope) == types:
                exact.add(path)
            elif case == fn and types and scope and in_module:
                loose.add(path)  # a test method inherited from a base class
    named = {p for p in exact if module in [re.sub(r"\W", "_", part) for part in p.split("/")[:-1]]}
    return named or exact or loose


def files_of_failed_test(classname: str, name: str, cases: Dict[str, List[Case]],
                         crates: Dict[str, Tuple[str, str]]) -> Set[str]:
    """Rust or Swift files that define a failed test. ``crates`` is path -> (crate name, path inside the crate)."""
    if not name:
        return set()
    return _rust_files(classname, name, cases, crates) or _swift_files(classname, name, cases)
