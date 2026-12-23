"""Baseline comparison between two scan reports (DEV-285).

Pure functions over two report dicts that ``agtoosa scan`` already wrote: nothing here opens a repository or a
graph. Every string was cleaned when the report was built; rendering still goes through ``code_span`` so a hostile
name stays inert.
"""

from typing import Any, Dict, List, Mapping, Optional

from agtoosa.workflow.scan_report import code_span

COVERAGE_FIELDS = (
    ("files_scanned", ("summary", "files_scanned")),
    ("parser_coverage_pct", ("languages", "coverage_pct")),
    ("files_with_parser", ("languages", "files_with_parser")),
    ("untested_source_files", ("tests", "untested_source_files")),
    ("dead_code_candidates", ("dead_code", "candidates")),
)


def _dig(report: Mapping[str, Any], path: tuple) -> Any:
    cur: Any = report
    for key in path:
        cur = cur.get(key) if isinstance(cur, Mapping) else None
    return cur


def cycle_key(row: Mapping[str, Any]) -> str:
    """A cycle is the same cycle when it touches the same files through the same symbols."""
    names = sorted(str(m.get("name", "")) for m in row.get("members", []))
    return "|".join(sorted(row.get("files", []))) + "#" + ",".join(names)


def _rows_by_key(rows: List[Mapping[str, Any]]) -> Dict[str, Mapping[str, Any]]:
    return {cycle_key(r): r for r in rows}


def _fan_in(report: Mapping[str, Any]) -> Dict[str, int]:
    return {r["path"]: int(r["files_depending_on_it"]) for r in report.get("hotspots", {}).get("fan_in", [])}


def diff_reports(baseline: Mapping[str, Any], current: Mapping[str, Any]) -> Dict[str, Any]:
    """New and resolved cycles, hotspot movement and coverage change from ``baseline`` to ``current``."""
    old_c, new_c = _rows_by_key(baseline.get("cycles", [])), _rows_by_key(current.get("cycles", []))
    old_h, new_h = _fan_in(baseline), _fan_in(current)
    coverage: Dict[str, Any] = {}
    for name, path in COVERAGE_FIELDS:
        before, after = _dig(baseline, path), _dig(current, path)
        delta = round(after - before, 2) if isinstance(before, (int, float)) and isinstance(after, (int, float)) else None
        coverage[name] = {"before": before, "after": after, "delta": delta}
    caveats: List[str] = []
    for label, rep in (("baseline", baseline), ("current", current)):
        if _dig(rep, ("summary", "truncated")):
            caveats.append(f"the {label} scan stopped early at its {_dig(rep, ('summary', 'truncated'))} limit, so counts are not comparable")
    if _dig(baseline, ("source", "target")) != _dig(current, ("source", "target")):
        caveats.append("the two scans are of different targets")
    return {
        "baseline": {"generated_at": baseline.get("generated_at"), "commit": _dig(baseline, ("source", "commit"))},
        "current": {"generated_at": current.get("generated_at"), "commit": _dig(current, ("source", "commit"))},
        "cycles": {
            "new": [new_c[k] for k in sorted(set(new_c) - set(old_c))],
            "resolved": [old_c[k] for k in sorted(set(old_c) - set(new_c))],
            "unchanged": len(set(old_c) & set(new_c)),
        },
        "hotspots": {
            "new": [{"path": p, "files_depending_on_it": n} for p, n in sorted(new_h.items()) if p not in old_h],
            "dropped": [{"path": p, "files_depending_on_it": n} for p, n in sorted(old_h.items()) if p not in new_h],
            "changed": [{"path": p, "before": old_h[p], "after": new_h[p]} for p in sorted(set(old_h) & set(new_h)) if old_h[p] != new_h[p]],
        },
        "coverage": coverage,
        "caveats": caveats,
    }


def has_changes(diff: Mapping[str, Any]) -> bool:
    hs = diff["hotspots"]
    return bool(diff["cycles"]["new"] or diff["cycles"]["resolved"] or hs["new"] or hs["dropped"] or hs["changed"]
                or any(v["delta"] for v in diff["coverage"].values()))


def counts(diff: Mapping[str, Any]) -> Dict[str, int]:
    hs = diff["hotspots"]
    return {"new_cycles": len(diff["cycles"]["new"]), "resolved_cycles": len(diff["cycles"]["resolved"]),
            "hotspots_changed": len(hs["new"]) + len(hs["dropped"]) + len(hs["changed"])}


def render_markdown(diff: Mapping[str, Any], title: Optional[str] = None, detail: bool = True) -> str:
    """The diff as markdown. ``detail=False`` keeps counts only, for digests about repositories others can read."""
    c, hs = diff["cycles"], diff["hotspots"]
    lines = [f"### {title or 'Changes since the baseline scan'}", ""]
    base, cur = diff["baseline"], diff["current"]
    lines.append(f"Baseline {code_span(base.get('generated_at') or 'unknown')} ({code_span((base.get('commit') or 'no commit')[:12])}) "
                 f"to current {code_span(cur.get('generated_at') or 'unknown')} ({code_span((cur.get('commit') or 'no commit')[:12])}).")
    for note in diff["caveats"]:
        lines.append(f"- Note: {code_span(note, 300)}")
    n = counts(diff)
    lines += ["", f"- Cycles: {n['new_cycles']} new, {n['resolved_cycles']} resolved, {c['unchanged']} unchanged",
              f"- Hotspots: {len(hs['new'])} new, {len(hs['dropped'])} dropped, {len(hs['changed'])} changed"]
    if detail:
        for tag, rows in (("New cycle", c["new"]), ("Resolved cycle", c["resolved"])):
            for r in rows:
                lines.append(f"  - {tag} of {r.get('length')}: " + ", ".join(code_span(p) for p in r.get("files", [])[:4]))
        for r in hs["new"]:
            lines.append(f"  - New hotspot {code_span(r['path'])}: {r['files_depending_on_it']} dependents")
        for r in hs["dropped"]:
            lines.append(f"  - Left the hotspot list {code_span(r['path'])}")
        for r in hs["changed"]:
            lines.append(f"  - Hotspot {code_span(r['path'])}: {r['before']} to {r['after']} dependents")
    lines += ["", "| Coverage | Before | After | Change |", "|---|---|---|---|"]
    for name, v in diff["coverage"].items():
        delta = "" if v["delta"] is None else f"{v['delta']:+g}"
        lines.append(f"| {name.replace('_', ' ')} | {v['before']} | {v['after']} | {delta} |")
    return "\n".join(lines) + "\n"
