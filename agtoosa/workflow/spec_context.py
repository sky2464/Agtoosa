"""Linked code for a new spec, and specs started from a scan suggestion (DEV-305).

Pure functions over data the caller already read: nothing here opens the graph, a scan or a source
file. The list is a suggestion for the person or AI writing the spec. It never makes the spec own a
file; only files named in the spec's tasks count for the drift gate.
"""

import math
import re
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from agtoosa.core.untrusted import code_span, sanitize
from agtoosa.workflow.scan_report import is_test_path

MAX_FILES = 5
MAX_NEIGHBOURS = 3
SECTION = "Linked code (suggested)"
BUILD_COMMAND = "agtoosa graph build"
SUGGESTION_NOTE = ("Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named "
                   "in Tasks belong to this spec.")

NAME_WEIGHT, STEM_WEIGHT, FOLDER_WEIGHT, DOC_WEIGHT = 3.0, 2.0, 1.0, 1.0
KEEP_SHARE = 0.4  # drop matches scoring far below the best one, unless the request names the file or symbol itself
SYMBOLS = ("function", "class", "table")
SKIPPED_PROVENANCE = ("unresolved", "ambiguous")  # name-only guesses would list code that is not a caller
WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
MENTION = re.compile(r"[\w./-]+")
STOP_WORDS = frozenset(
    "about add adds added after all also and any app are been before can change changes code could does done each every file "
    "files for from get gets has have how into its make makes more must new not now off one only out own pass passes same "
    "see set should show shown shows some spec specs take test tests that the their them then there they this time two use "
    "used user users uses using want was were what when where which will with work works would you your".split())


class ScanItemError(ValueError):
    """The scan has no such suggestion; nothing was written."""


def _terms(text: Any) -> Set[str]:
    """Lower-case words of prose or an identifier, split at case and underscores, with a plural ``s`` removed."""
    found = set()
    for raw in WORD.findall(str(text or "")):
        word = raw.lower()
        if len(word) < 3 or word in STOP_WORDS:
            continue
        found.add(word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word)
    return found


def _weights(node: Mapping[str, Any]) -> Dict[str, float]:
    """How strongly each word describes a node; the strongest place a word appears wins."""
    folder, _, base = str(node["path"]).rpartition("/")
    out: Dict[str, float] = {}
    for text, weight in ((node.get("docstring"), DOC_WEIGHT), (folder, FOLDER_WEIGHT), (base.rsplit(".", 1)[0], STEM_WEIGHT),
                         (node.get("name") if node["node_type"] in SYMBOLS else "", NAME_WEIGHT)):
        for word in _terms(text):
            out[word] = max(weight, out.get(word, 0.0))
    return out


def _is_code(node: Mapping[str, Any], suffixes: Iterable[str]) -> bool:
    path = str(node.get("path") or "")
    return (node.get("node_type") in SYMBOLS + ("file",) and path.endswith(tuple(suffixes))
            and not str(node["id"]).startswith("repo:"))


def _ranked_files(text: str, nodes: Sequence[Mapping[str, Any]]) -> List[Tuple[str, List[Mapping[str, Any]]]]:
    """Best matching source files, each with the symbols that matched."""
    mentions = {m.strip("./-") for m in MENTION.findall(text)}
    paths = {str(n["path"]) for n in nodes}
    # A path the request names is matched as a whole; its folder words would only pull in its neighbours.
    wanted = _terms(MENTION.sub(lambda m: " " if m.group(0).strip("./-") in paths else m.group(0), text))
    weights = [_weights(n) for n in nodes]
    seen_in = Counter(word for w in weights for word in w)
    files: Dict[str, List[Tuple[bool, float, Mapping[str, Any]]]] = defaultdict(list)
    for node, w in zip(nodes, weights):
        hits = [word for word in wanted if word in w]
        path, name = str(node["path"]), str(node.get("name") or "")
        # A plain word such as "price" is not a mention of a symbol; only an identifier or a path is.
        exact = path in mentions or (name in mentions and re.search(r"[_.\d]|[a-z][A-Z]", name) is not None)
        if exact or any(w[word] >= STEM_WEIGHT for word in hits):
            score = sum(w[word] * math.log(1 + len(nodes) / seen_in[word]) for word in hits)
            files[path].append((exact, score, node))
    if not files:
        return []
    cut = KEEP_SHARE * max(score for matched in files.values() for _, score, _ in matched)
    ranked = []
    for path, matched in files.items():
        matched.sort(key=lambda m: (-m[1], str(m[2]["id"])))
        best = matched[0][1]
        named = any(exact for exact, _, _ in matched)
        if named or best >= cut:
            ranked.append((not named, -best, path, [node for _, score, node in matched if score and score >= best * KEEP_SHARE]))
    ranked.sort(key=lambda r: r[:3])
    return [(path, matched) for _, _, path, matched in ranked[:MAX_FILES]]


def _neighbour(node: Mapping[str, Any]) -> Dict[str, Any]:
    return {"name": sanitize(node.get("name"), 120), "path": sanitize(node["path"], 300), "line": node.get("start_line")}


def linked_code(text: str, nodes: Sequence[Mapping[str, Any]], edges: Sequence[Mapping[str, Any]],
                suffixes: Iterable[str]) -> List[Dict[str, Any]]:
    """Up to five source files the text points to, each with its direct callers and the tests that reach it."""
    code = {str(n["id"]): n for n in nodes if _is_code(n, suffixes)}
    picked = _ranked_files(text, [n for n in code.values() if not is_test_path(str(n["path"]))])
    incoming: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for edge in edges:
        if edge.get("edge_type") in ("calls", "verifies") and edge.get("provenance") not in SKIPPED_PROVENANCE:
            source, target = code.get(str(edge["source_id"])), code.get(str(edge["target_id"]))
            if source is not None and target is not None and source["path"] != target["path"]:
                incoming[str(edge["target_id"])].append(source)
    in_file: Dict[str, List[str]] = defaultdict(list)
    for node_id, node in code.items():
        in_file[str(node["path"])].append(node_id)

    out = []
    for path, matched in picked:
        symbols = [n for n in matched if n["node_type"] in SYMBOLS]
        # A match on the file name alone says nothing about which symbol changes, so take the whole file.
        targets = [str(n["id"]) for n in symbols] or in_file[path]
        sources = {str(s["id"]): s for t in targets for s in incoming[t]}
        ordered = sorted(sources.values(), key=lambda s: (str(s["path"]), s.get("start_line") or 0, str(s["name"])))
        callers = [_neighbour(s) for s in ordered if not is_test_path(str(s["path"]))]
        tests = [_neighbour(s) for s in ordered if is_test_path(str(s["path"]))]
        out.append({"path": sanitize(path, 300), "symbols": [_neighbour(s) for s in symbols[:MAX_NEIGHBOURS]],
                    "callers": callers[:MAX_NEIGHBOURS], "callers_total": len(callers),
                    "tests": tests[:MAX_NEIGHBOURS], "tests_total": len(tests)})
    return out


def missing_note(has_graph: bool, stale: Optional[str], linked: Sequence[Mapping[str, Any]]) -> str:
    """Why the list is missing or may be out of date, with the command to run; empty when it can be trusted."""
    if not has_graph:
        return f"No linked code: this project has no graph yet. Run `{BUILD_COMMAND}`, then look with `agtoosa query \"<request>\"`."
    if stale:
        lead = "This list may be out of date" if linked else "No linked code found, and the graph may be out of date"
        return f"{lead}: {sanitize(stale, 400)} Run `{BUILD_COMMAND}`."
    if not linked:
        return "No linked code: nothing in the graph matches this request. Look with `agtoosa query \"<request>\"`."
    return ""


def _names(items: Sequence[Mapping[str, Any]], total: int, empty: str) -> str:
    if not items:
        return empty
    more = f" and {total - len(items)} more" if total > len(items) else ""
    return ", ".join(f"`{code_span(i['name'], 120)}` in `{code_span(i['path'], 300)}`" for i in items) + more


def _lines(linked: Sequence[Mapping[str, Any]]) -> List[str]:
    out = []
    for item in linked:
        symbols = ", ".join(f"`{code_span(s['name'], 120)}`" for s in item["symbols"])
        out.append(f"- `{code_span(item['path'], 300)}`" + (f": {symbols}" if symbols else ""))
        out.append("  - Called by: " + _names(item["callers"], item["callers_total"], "nothing outside this file"))
        out.append("  - Tests: " + _names(item["tests"], item["tests_total"], "none found"))
    return out


def render_section(linked: Sequence[Mapping[str, Any]], note: str) -> str:
    """The spec section, or nothing when there is no list to save."""
    if not linked:
        return ""
    return "\n".join([f"## {SECTION}", "", SUGGESTION_NOTE] + ([note] if note else []) + [""] + _lines(linked)) + "\n"


def render_text(linked: Sequence[Mapping[str, Any]], note: str) -> str:
    """The same list for the terminal."""
    out = ["   Linked code (suggested):"] + ["   " + line.replace("`", "") for line in _lines(linked)] if linked else []
    return "\n".join(out + ([f"   ⚠️  {note}"] if note else []))


def from_scan_item(report: Mapping[str, Any], scan_id: str, item_id: str) -> Dict[str, Any]:
    """Title, task and source section for one suggestion in a scan report."""
    backlog = [i for i in report.get("backlog") or [] if isinstance(i, Mapping)]
    item = next((i for i in backlog if i.get("id") == item_id), None)
    if item is None:
        known = ", ".join(sanitize(i.get("id"), 20) for i in backlog[:10]) or "none"
        raise ScanItemError(f"scan {scan_id!r} has no suggestion {item_id!r}; it has: {known}")
    title, reason = sanitize(item.get("title"), 200), sanitize(item.get("rationale"), 400)
    paths = list(dict.fromkeys(sanitize(c.get("path"), 300) for c in item.get("citations") or [] if c.get("path")))
    section = ["## Scan suggestion", "", f"- Source: scan `{code_span(scan_id, 100)}`, item `{code_span(item_id, 20)}`",
               f"- Reason: {reason}"] + [f"- Cited: `{code_span(p, 300)}`" for p in paths]
    return {"title": title, "reason": reason, "paths": paths, "section": "\n".join(section) + "\n"}


def scan_task(title: str, paths: Sequence[str]) -> str:
    """One starting task that names the cited files, so an approved spec owns them."""
    rest = []
    for path in paths:
        span = f"`{code_span(path, 300)}`"
        if path in title and "`" not in title:
            title = title.replace(path, span, 1)
        else:
            rest.append(span)
    return title + (f" in {', '.join(rest)}" if rest else "")
