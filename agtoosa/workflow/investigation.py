"""Cited investigation answers with visible uncertainty (DEV-068).

Pure logic: the CLI passes in retrieved graph facts. An answer is only built from
those facts; every claim carries a citation bound to a published snapshot, and a
question with no evidence, conflicting candidates, unresolved links or unexamined
files says so instead of inventing an answer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

IMPACT_WORDS = ("impact", "affect", "break", "depends", "depend", "used by", "who calls", "callers")


@dataclass
class Citation:
    node_id: str
    path: str
    line: int | None
    snapshot: str

    def render(self) -> str:
        loc = f"{self.path}:{self.line}" if self.line else self.path
        return f"{loc} [{self.node_id} @ {self.snapshot}]"


@dataclass
class Answer:
    question: str
    status: str  # grounded | uncertain | unknown
    summary: str
    citations: list[Citation] = field(default_factory=list)
    paths: list[dict[str, Any]] = field(default_factory=list)
    uncertainty: list[str] = field(default_factory=list)
    missing_evidence: list[str] = field(default_factory=list)
    snapshot: str = "unpublished"
    fresh: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "question": self.question, "status": self.status, "summary": self.summary,
            "snapshot": self.snapshot, "fresh": self.fresh,
            "citations": [c.__dict__ for c in self.citations], "paths": self.paths,
            "uncertainty": self.uncertainty, "missing_evidence": self.missing_evidence,
        }


def is_impact_question(question: str) -> bool:
    q = question.lower()
    return any(w in q for w in IMPACT_WORDS)


def build_answer(question: str, hits: list[dict], neighbors: dict[str, list[dict]],
                 snapshot: dict | None, unexamined: list[str], max_citations: int = 8) -> Answer:
    snap_id = (snapshot or {}).get("id") or "unpublished"
    ans = Answer(question=question, status="unknown", summary="", snapshot=snap_id, fresh=snapshot is not None and not unexamined)
    if snapshot is None:
        ans.uncertainty.append("no published snapshot: results may not reflect the current source; inspect the files directly")
    if unexamined:
        ans.uncertainty.append(f"{len(unexamined)} file(s) failed extraction and are not covered: {', '.join(unexamined[:5])}")
    if not hits:
        ans.summary = "No evidence in the graph answers this question."
        ans.missing_evidence.append("no node matched the question terms; the topic may be undocumented, unindexed or phrased differently")
        return ans

    shown = hits[:max_citations]
    ans.citations = [Citation(h["id"], h.get("path", ""), h.get("start_line"), snap_id) for h in shown]

    names: dict[str, set[str]] = {}
    for h in hits:
        names.setdefault(h["name"], set()).add(h["id"])
    for name, ids in sorted(names.items()):
        if len(ids) > 1:
            ans.uncertainty.append(f"'{name}' is ambiguous: {len(ids)} candidates ({', '.join(sorted(ids)[:4])}); no single target is claimed")

    if is_impact_question(question):
        for h in shown:
            for nb in neighbors.get(h["id"], []):
                src, dst = (nb["id"], h["id"]) if nb["direction"] == "in" else (h["id"], nb["id"])
                unresolved = nb.get("provenance") == "unresolved"
                ans.paths.append({"from": src, "edge": nb["edge_type"], "to": dst, "provenance": nb.get("provenance"),
                                  "path": nb.get("path", ""), "line": nb.get("start_line")})
                if unresolved:
                    ans.uncertainty.append(f"link {src} -{nb['edge_type']}-> {dst} is unresolved and not proof of impact")
        if not ans.paths:
            ans.missing_evidence.append("no directed relationships found for the matched symbols; absence of edges is not proof of no impact")

    ans.status = "uncertain" if ans.uncertainty or ans.missing_evidence else "grounded"
    kinds = sorted({h.get("node_type", "node") for h in shown})
    ans.summary = (f"{len(hits)} graph node(s) match ({', '.join(kinds)}); "
                   f"{len(ans.citations)} cited. Matches show where the topic appears; they do not by themselves establish causation.")
    return ans


def render(ans: Answer) -> str:
    out = [f"Question: {ans.question}", f"Status: {ans.status.upper()}  snapshot: {ans.snapshot}  "
           f"{'current' if ans.fresh else 'freshness not guaranteed'}", ans.summary]
    if ans.citations:
        out.append("Citations:")
        out.extend(f"  - {c.render()}" for c in ans.citations)
    if ans.paths:
        out.append("Directed paths:")
        out.extend(f"  - {p['from']} --{p['edge']}--> {p['to']} ({p['provenance']})" for p in ans.paths)
    for label, items in (("Uncertainty", ans.uncertainty), ("Missing evidence", ans.missing_evidence)):
        if items:
            out.append(f"{label}:")
            out.extend(f"  - {i}" for i in items)
    return "\n".join(out)
