"""Architectural Memory Bank: Storing team decisions, architectural lessons, and design rules.

Rules live in ``docs/architecture-rules.md`` so they are committed with the code and survive a deleted
graph database (DEV-304). The graph keeps a node per rule for linking and querying. A rule may be
limited to path globs; Agtoosa mirrors those into ``.claude/rules/``.
"""

from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import safe_write
from agtoosa.core.model import Node, Edge, NodeType, EdgeType
from agtoosa.graph.store import GraphStore


RULES_FILE = Path("docs") / "architecture-rules.md"
CLAUDE_RULES = Path(".claude") / "rules"
MANAGED_MARK = "<!-- managed by agtoosa: edit docs/architecture-rules.md instead -->"
FILE_HEADER = """# Architecture rules

Rules recorded with `agtoosa review remember`. One rule per bullet; edit or delete them here.
"""
_META = re.compile(r"\s*<!-- rule (\{.*\}) -->\s*$")


def _one_line(text: str) -> str:
    return " ".join(str(text).replace("<!--", "").replace("-->", "").split())


def _glob_hits(rel: str, pattern: str) -> bool:
    """Match a repo-relative path against a glob where ``*`` stays in one folder and ``**`` crosses them."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        else:
            ch = pattern[i]
            out += "[^/]*" if ch == "*" else "[^/]" if ch == "?" else re.escape(ch)
            i += 1
    return re.fullmatch(out, rel) is not None


class ArchitecturalMemory:
    """Stores and queries institutional memory, design rules, and historical review findings."""

    def __init__(self, store: GraphStore, root: Optional[Path] = None):
        self.store = store
        parent = Path(store.db_path).parent
        self.root = Path(root) if root else (parent.parent if parent.name == ".agtoosa" else parent)

    def _slugify(self, text: str) -> str:
        s = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower())
        return s[:40].strip("_")

    # ---- the rules file -------------------------------------------------------------------------

    def _rule_id(self, lesson: str, taken: set) -> str:
        slug = self._slugify(lesson) or "rule"
        node_id = f"concept:memory:{slug}"
        if node_id in taken or slug == "rule":
            node_id += "_" + hashlib.sha256(lesson.encode("utf-8")).hexdigest()[:6]
        return node_id

    def _read_file(self) -> List[Dict[str, Any]]:
        path = self.root / RULES_FILE
        if not path.is_file():
            return []
        rules: List[Dict[str, Any]] = []
        taken: set = set()
        for line in path.read_text(encoding="utf-8", errors="ignore").split("\n"):
            if not line.startswith(("- ", "* ")):
                continue
            meta: Dict[str, Any] = {}
            found = _META.search(line)
            if found:
                try:
                    meta = json.loads(found.group(1))
                except ValueError:
                    meta = {}
                line = line[:found.start()]
            text = line[2:].strip()
            if not text:
                continue
            node_id = self._rule_id(text, taken)
            taken.add(node_id)
            rules.append({"id": node_id, "name": f"Architectural Rule: {(self._slugify(text) or 'rule').replace('_', ' ').title()}",
                          "rule": text, "domain": meta.get("domain") or "global", "paths": meta.get("paths") or [],
                          "tags": meta.get("tags") or [], "created_at": meta.get("created"),
                          "seen": meta.get("seen", 1), "check": meta.get("check")})
        return rules

    def _write_file(self, rules: List[Dict[str, Any]]) -> None:
        path = self.root / RULES_FILE
        # Keep whatever a person wrote above the first rule.
        head = FILE_HEADER
        if path.is_file():
            lines = path.read_text(encoding="utf-8", errors="ignore").split("\n")
            first = next((i for i, ln in enumerate(lines) if ln.startswith(("- ", "* "))), len(lines))
            head = "\n".join(lines[:first]).rstrip("\n") + "\n"
        body = []
        for r in rules:
            meta = {"domain": r["domain"], "paths": r["paths"], "tags": r["tags"], "created": r["created_at"], "seen": r["seen"]}
            if r.get("check"):
                meta["check"] = r["check"]
            body.append(f"- {r['rule']} <!-- rule {json.dumps(meta).replace('>', chr(92) + 'u003e')} -->")
        safe_write.write(path, head + "\n" + "\n".join(body) + "\n", root=self.root, label="architecture rules")

    def sync_claude_rules(self) -> List[str]:
        """Mirror path-scoped rules into ``.claude/rules/`` and drop managed files no rule needs."""
        groups: Dict[tuple, List[str]] = {}
        for r in self._read_file():
            if r["paths"]:
                groups.setdefault(tuple(sorted(r["paths"])), []).append(r["rule"])
        folder = self.root / CLAUDE_RULES
        written = []
        for paths, texts in groups.items():
            name = "agtoosa-" + hashlib.sha256("\n".join(paths).encode("utf-8")).hexdigest()[:8] + ".md"
            front = "---\npaths:\n" + "".join(f"  - {json.dumps(p)}\n" for p in paths) + "---\n"
            text = front + MANAGED_MARK + "\n\n" + "".join(f"- {t}\n" for t in texts)
            target = folder / name
            if not target.is_file() or target.read_text(encoding="utf-8", errors="ignore") != text:
                safe_write.write(target, text, root=self.root, label="scoped rule")
            written.append(name)
        for old in folder.glob("agtoosa-*.md") if folder.is_dir() else []:
            if old.name not in written and MANAGED_MARK in old.read_text(encoding="utf-8", errors="ignore"):
                old.unlink()
        return written

    # ---- the graph ------------------------------------------------------------------------------

    def _node(self, rule: Dict[str, Any]) -> Node:
        return Node(
            id=rule["id"],
            name=rule["name"],
            node_type=NodeType.CONCEPT,
            path=".agtoosa/memory",
            docstring=rule["rule"],
            metadata={
                "kind": "architectural_memory",
                "domain": rule["domain"],
                "tags": rule["tags"],
                "created_at": rule["created_at"],
                "filed": True,
            }
        )

    def _database_rules(self) -> List[Dict[str, Any]]:
        with self.store._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, name, docstring, metadata_json
                FROM nodes
                WHERE node_type = 'concept'
                  AND metadata_json LIKE '%architectural_memory%';
                """
            ).fetchall()
        rules = []
        for r in rows:
            meta = json.loads(r["metadata_json"]) if r["metadata_json"] else {}
            rules.append({"id": r["id"], "name": r["name"], "rule": r["docstring"], "domain": meta.get("domain", "global"),
                          "paths": [], "tags": meta.get("tags", []), "created_at": meta.get("created_at"),
                          "seen": 1, "check": None, "filed": meta.get("filed", False)})
        return rules

    def _load(self) -> List[Dict[str, Any]]:
        """Rules from the file, after copying in any that only the database holds (recorded before DEV-304)."""
        rules = self._read_file()
        known = {_one_line(r["rule"]) for r in rules}
        legacy = [r for r in self._database_rules() if not r["filed"] and r["rule"] and _one_line(r["rule"]) not in known]
        if not legacy:
            return rules
        for r in legacy:
            r["rule"] = _one_line(r["rule"])
        try:
            self._write_file(rules + legacy)
        except (OSError, safe_write.SafeWriteError):
            return rules + legacy
        self.store.insert_batch([self._node(r) for r in legacy], [])
        return self._read_file()

    # ---- public ---------------------------------------------------------------------------------

    def remember(self, lesson: str, domain: Optional[str] = None, tags: Optional[List[str]] = None,
                 paths: Optional[List[str]] = None) -> Node:
        """Store an architectural lesson or design invariant. Recording it again raises its ``seen`` count."""
        lesson = _one_line(lesson)
        if not lesson:
            raise ValueError("a rule needs some text")
        globs = [_one_line(p).removeprefix("./") for p in paths or [] if _one_line(p)]
        rules = self._load()
        rule = next((r for r in rules if r["rule"].lower() == lesson.lower()), None)
        if rule is None:
            rule = {"id": self._rule_id(lesson, {r["id"] for r in rules}), "rule": lesson, "domain": domain or "global",
                    "paths": globs, "tags": tags or [], "created_at": datetime.now(timezone.utc).isoformat(), "seen": 1,
                    "check": None, "name": f"Architectural Rule: {(self._slugify(lesson) or 'rule').replace('_', ' ').title()}"}
            rules.append(rule)
        else:
            rule["seen"] += 1
            rule["domain"] = domain or rule["domain"]
            rule["paths"] = sorted(set(rule["paths"]) | set(globs))
            rule["tags"] = sorted(set(rule["tags"]) | set(tags or []))
        self._write_file(rules)
        self.sync_claude_rules()

        node = self._node(rule)
        node.metadata["seen"] = rule["seen"]
        edges: List[Edge] = []
        # If domain specified, link to relevant file or class nodes
        if domain:
            with self.store._get_connection() as conn:
                matched_nodes = conn.execute(
                    "SELECT id FROM nodes WHERE path LIKE ? OR name LIKE ? LIMIT 5;",
                    (f"%{domain}%", f"%{domain}%")
                ).fetchall()
                for (mid,) in matched_nodes:
                    edges.append(Edge(
                        source_id=node.id,
                        target_id=mid,
                        edge_type=EdgeType.REFERENCES,
                        provenance="architectural_memory"
                    ))

        self.store.insert_batch([node], edges)
        return node

    def rule_by_id(self, rule_id: str) -> Optional[Dict[str, Any]]:
        return next((r for r in self._load() if r["id"] == rule_id or r["id"] == f"concept:memory:{rule_id}"), None)

    def record_check(self, rule_id: str, check: str) -> None:
        """Note on the rule that the policy contract now enforces it."""
        rules = self._load()
        for r in rules:
            if r["id"] == rule_id:
                r["check"] = check
        self._write_file(rules)

    def reflect(self, domain: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve stored architectural rules and team lessons."""
        rules = self._load()
        if domain:
            return [r for r in rules if r["domain"] in (domain, "global")]
        return rules

    def get_relevant_rules(self, domain_or_text: Optional[str] = None, files: Optional[List[str]] = None) -> List[str]:
        """Rules to inject into AI Context Packs.

        A path-scoped rule applies only when one of ``files`` matches it (``files=None`` means the files
        are not known yet, so every scoped rule is still a candidate). A rule with a domain applies when
        the text names it; a global rule always applies. Nothing matching returns nothing.
        """
        rules = self._load()
        if domain_or_text is None and files is None:
            return [r["rule"] for r in rules]
        text = (domain_or_text or "").lower()
        scoped, named, general = [], [], []
        for r in rules:
            if r["paths"]:
                if files is None or any(_glob_hits(f, p) for f in files for p in r["paths"]):
                    scoped.append(r["rule"])
                continue
            domain = str(r["domain"]).lower()
            if domain == "global":
                general.append(r["rule"])
            elif domain in text or any(word in r["rule"].lower() for word in text.split() if len(word) > 4):
                named.append(r["rule"])
        return scoped + named + general
