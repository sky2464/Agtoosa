"""Turn recorded Swift calls into edges, only when exactly one target is possible (DEV-301).

Everything derived here carries provenance ``swift_link`` and is rebuilt from the recorded
placeholders on every run, so an incremental build always equals a clean one.
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any, Optional

PROVENANCE = "swift_link"


def _labels_fit(params: list, labels: list[str], trailing: int) -> bool:
    """True when a call with these argument labels could be this declaration."""
    position = 0
    for label in labels:
        while position < len(params):
            name, default, variadic = params[position]
            if name == label:
                if not variadic:
                    position += 1
                break
            if variadic and label == "_":
                position += 1
                continue
            if not (default or variadic):
                return False
            position += 1
        else:
            return False
    rest = params[position:]
    required = sum(1 for _, default, variadic in rest if not (default or variadic))
    return required <= trailing <= len(rest)


class _Index:
    def __init__(self, conn) -> None:
        self.types: dict[str, list[dict]] = defaultdict(list)
        self.functions: dict[tuple[str, str], list[dict]] = defaultdict(list)
        self.members: dict[str, set[str]] = defaultdict(set)
        self.inherits: set[str] = set()
        for node_id, name, node_type, path, raw in conn.execute(
                "SELECT id, name, node_type, path, metadata_json FROM nodes "
                "WHERE path LIKE '%.swift' AND node_type IN ('file', 'class', 'function');").fetchall():
            meta = json.loads(raw) if raw else {}
            if meta.get("language") != "swift":
                continue
            record = {**meta, "id": node_id, "name": name, "path": path}
            if node_type == "file":
                for scope, found in meta.get("swift_members", {}).items():
                    self.members[scope].update(found)
                self.inherits.update(meta.get("swift_conforming", []))
            elif node_type == "class":
                self.types[name].append(record)
                if meta.get("inherits"):
                    self.inherits.add(name)
            else:
                self.functions[(meta.get("class", ""), meta.get("short", name))].append(record)

    def declared(self, name: str, path: str) -> Optional[dict]:
        """The one type ``name`` can mean from ``path``: a same-file one wins, private ones stay private."""
        found = self.types.get(name, [])
        local = [t for t in found if t["path"] == path]
        visible = local or [t for t in found if not t.get("private")]
        return visible[0] if len(visible) == 1 else None

    def lookup_type(self, parts: list[str], scope: str, path: str) -> Optional[str]:
        """Resolve a written type name from inside ``scope``, innermost first."""
        outer = scope.split(".") if scope else []
        for depth in range(len(outer), -1, -1):
            if parts[0] in self.members.get(".".join(outer[:depth]), set()):
                return None  # a property or typealias hides the type name
            name = ".".join(outer[:depth] + parts)
            if name in self.types:
                return name if self.declared(name, path) else None
        name = ".".join(parts)
        return name if (name, "") != ("", "") and any(k[0] == name for k in self.functions) else None

    def pick(self, owner: str, name: str, call: dict, path: str, static: bool) -> tuple[bool, Optional[dict]]:
        """(name is declared on owner, the single callable target or None)."""
        declared = self.functions.get((owner, name), [])
        fit = [f for f in declared
               if (not owner or bool(f.get("static")) == static)
               and (not f.get("private") or f["path"] == path)
               and _labels_fit(f.get("params", []), call["labels"], call["trailing"])]
        return bool(declared), fit[0] if len(fit) == 1 else None

    def target_of(self, call: dict, path: str) -> Optional[str]:
        scope, mode, static = call["scope"], call["mode"], bool(call["static"])
        if mode == "ctor":
            name = self.lookup_type(call["type"], scope, path)
            declared = self.declared(name, path) if name else None
            return declared["id"] if declared else None
        if mode == "typed":
            owner = self.lookup_type(call["type"], scope, path)
            found = self.pick(owner, call["name"], call, path, True)[1] if owner else None
            return found["id"] if found else None
        if mode == "self":
            # ``Self.m`` is always static; ``self.m`` follows the context it is written in.
            found = self.pick(scope, call["name"], call, path, static or bool(call.get("upper")))[1] if scope else None
            return found["id"] if found else None
        name = call["name"]
        if scope:
            declared, found = self.pick(scope, name, call, path, static)
            if declared:
                return found["id"] if found else None
            parts = scope.split(".")
            for depth in range(len(parts), 0, -1):
                outer = ".".join(parts[:depth])
                # Members, inherited members or an unknown external type could all win over a global.
                if (name in self.members.get(outer, set()) or outer in self.inherits
                        or (outer, name) in self.functions or not self.declared(outer, path)):
                    return None
        found = self.pick("", name, call, path, False)[1]
        return found["id"] if found else None


def connect_swift_edges(conn) -> dict[str, int]:
    """Rebuild every derived Swift edge on the caller's open connection."""
    conn.execute("DELETE FROM edges WHERE provenance = ?;", (PROVENANCE,))
    recorded = conn.execute(
        "SELECT e.source_id, e.metadata_json, n.path FROM edges e JOIN nodes n ON n.id = e.source_id "
        "WHERE e.target_id LIKE 'swift_call:%';").fetchall()
    functions_present = conn.execute("SELECT 1 FROM nodes WHERE path LIKE '%.swift' LIMIT 1;").fetchone()
    if not functions_present:
        return {"calls": 0, "contains": 0}
    index = _Index(conn)
    edges: set[tuple[str, str, str]] = set()
    for source_id, raw, path in recorded:
        call: dict[str, Any] = json.loads(raw)
        target = index.target_of(call, path)
        if target and target != source_id:
            edges.add((source_id, target, "calls"))

    # Members declared in an extension in another file belong to the type.
    for (owner, _), found in index.functions.items():
        for func in found:
            declared = index.declared(owner, func["path"]) if owner else None
            if declared and declared["path"] != func["path"]:
                edges.add((declared["id"], func["id"], "contains"))

    conn.executemany(
        "INSERT INTO edges (source_id, target_id, edge_type, provenance, metadata_json) VALUES (?, ?, ?, ?, '{}');",
        [(source, target, kind, PROVENANCE) for source, target, kind in sorted(edges)])
    counted = {"calls": 0, "contains": 0}
    for _, _, kind in edges:
        counted[kind] += 1
    return counted
