"""Capability and evidence ledger (DEV-069).

States are deliberately conservative:
  implementation-present  code exists; no measurement
  limited                 present with declared limits, or measured below full scope
  planned                 declared but not built
  measured                scored against a gold corpus (scope and counts attached)
  acceptance-verified     reserved: needs a recorded paired run; never set automatically
A comparative claim without a recorded run stays ``pending``.
"""

from __future__ import annotations

from typing import Any

STATES = ("implementation-present", "limited", "planned", "measured", "acceptance-verified")

CONTENT_FORMATS = {
    "markdown/text sections": ("implementation-present", "line-range citations, stable repeated-heading ids"),
    "docx/xlsx/pptx (stdlib)": ("limited", "text only; no tables/images/comments; size and DOCTYPE limits"),
    "pdf": ("planned", "needs an optional adapter"),
    "image/OCR": ("planned", "needs an optional adapter"),
    "audio/video transcription": ("planned", "needs an optional adapter"),
}


REQUIRED_RUN_FIELDS = ("run_id", "date", "competitor", "competitor_version", "agtoosa_version", "corpus",
                       "corpus_split", "metric", "scope", "agtoosa_result", "competitor_result", "command", "environment")
PINNED_COMPETITOR = "1cd9a36c0c57a661d2d2234bc3207e887e1ba104"


def validate_run(run: dict) -> list[str]:
    """Problems that stop a comparison record from counting as evidence."""
    problems = [f"missing '{k}'" for k in REQUIRED_RUN_FIELDS if run.get(k) in (None, "", {}, [])]
    if not problems and run["competitor_version"] != PINNED_COMPETITOR:
        problems.append("competitor_version is not the pinned commit")
    if not problems and run["corpus_split"] not in ("development", "held_out"):
        problems.append("corpus_split must be development or held_out")
    return problems


def split_runs(runs: list[dict] | None) -> tuple[list[dict], list[dict]]:
    valid, invalid = [], []
    for r in runs or []:
        probs = validate_run(r)
        (invalid if probs else valid).append({**r, "problems": probs} if probs else r)
    return valid, invalid


def build_ledger(capabilities: list[dict], evaluation: dict | None, runs: list[dict] | None = None,
                 held_out: dict | None = None) -> dict[str, Any]:
    """capabilities: dicts with family/tier/backend/limitations; evaluation: evaluator output or None."""
    rows = []
    families = (evaluation or {}).get("families", {})
    held = (held_out or {}).get("families", {})
    for cap in capabilities:
        name = cap["family"]
        state = "limited" if cap["tier"] in ("limited_fallback", "planned") else "implementation-present"
        if cap["tier"] == "planned":
            state = "planned"
        measured = None
        key = {"javascript_typescript": "typescript"}.get(name, name)
        if key in families:
            fam = families[key]
            measured = {m: fam[m] for m in ("node_precision", "node_recall", "edge_precision", "edge_recall")}
            measured["scope"] = "smoke corpus (tests/fixtures/trusted_graph)"
            measured["counts"] = {"nodes": {k: fam["nodes"][k] for k in ("tp", "fp", "fn")},
                                  "edges": {k: fam["edges"][k] for k in ("tp", "fp", "fn")}}
            if key in held:
                measured["held_out"] = {m: held[key][m] for m in ("node_precision", "node_recall", "edge_precision", "edge_recall")}
            state = "measured" if state != "planned" else state
        rows.append({"capability": name, "kind": "language", "state": state, "backend": cap["backend"],
                     "tier": cap["tier"], "limitations": cap["limitations"], "measured": measured})
    for fmt, (state, note) in CONTENT_FORMATS.items():
        rows.append({"capability": fmt, "kind": "content", "state": state, "limitations": [note], "measured": None})
    recorded, rejected = split_runs(runs)
    comparison = {
        "state": "pending" if not recorded else "recorded",
        "runs": recorded,
        "rejected_runs": rejected,
        "note": "No paired Graphify comparison run is recorded; no parity or superiority claim is supported."
                if not recorded else "Claims must cite the exact run and scoped metric.",
    }
    unmeasured = [r["capability"] for r in rows if r["kind"] == "language" and r["measured"] is None]
    return {"rows": rows, "comparison": comparison, "unmeasured_languages": unmeasured,
            "full_scope_claim_allowed": not unmeasured and bool(recorded)}


def render_markdown(ledger: dict) -> str:
    out = ["# Capability and evidence ledger", "",
           "| Capability | Kind | State | Evidence / limits |", "|---|---|---|---|"]
    for r in ledger["rows"]:
        m = r.get("measured")
        ev = "; ".join(r["limitations"][:2]) or "-"
        if m:
            ev = (f"nodes P={m['node_precision']} R={m['node_recall']}, edges P={m['edge_precision']} "
                  f"R={m['edge_recall']} ({m['scope']}); " + ev)
            h = m.get("held_out")
            if h:
                ev = (f"held-out nodes P={h['node_precision']} R={h['node_recall']}, edges P={h['edge_precision']} "
                      f"R={h['edge_recall']}; " + ev)
        out.append(f"| {r['capability']} | {r['kind']} | {r['state']} | {ev} |")
    c = ledger["comparison"]
    out += ["", f"**Paired comparison:** {c['state']}. {c['note']}", ""]
    if ledger["unmeasured_languages"]:
        out.append("**Not measured:** " + ", ".join(ledger["unmeasured_languages"]))
    out.append(f"**Full-scope parity claim allowed:** {'yes' if ledger['full_scope_claim_allowed'] else 'no'}")
    return "\n".join(out) + "\n"
