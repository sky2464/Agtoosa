"""Dogfood tracks: work on Agtoosa's own engine, or build its next product specs.

Inside the Agtoosa repository the same /ag commands serve two kinds of work. ``engine`` is
internal logic improvement (parser, graph, core, evaluator). ``product`` is building the next
specs from the Master-Plan queue. The track is stored per working copy in ``.agtoosa/track.json``
and can be overridden for one request by saying so. Outside the Agtoosa repository the track
is always ``product`` and the setting is ignored.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict

CONFIG = Path(".agtoosa") / "track.json"
TRACKS = ("engine", "product")
DEFAULT_TRACK = "product"

RULES: Dict[str, Dict[str, Any]] = {
    "engine": {
        "what": "Improve Agtoosa's own logic: parser, graph, core, evaluator, reliability.",
        "plan": [
            "Plan against EPIC-002 (docs/specs/epic-002-*.md) or a spec that names an engine module.",
            "State the measurable claim first (a metric, a failing case, a gate) before changing code.",
            "Name the engine modules touched; criteria must be checkable by a test or by scripts/evaluate_graph_quality.py.",
            "docs/knowledge-coverage.md lists what is measured and what is not; pick work with a measurable claim.",
        ],
        "build": [
            "Start with a failing test or a new labelled case in tests/fixtures/trusted_graph/gold.json.",
            "Run `PYTHONPATH=. python scripts/evaluate_graph_quality.py`; do not lower a floor to pass.",
            "Rebuild the graph from scratch (`rm -f .agtoosa/graph.db*`) before `agtoosa review --strict`.",
            "Avoid helper names equal to existing graph symbols (log, split, link, lookup, search, add).",
        ],
        "ship": ["Update docs/knowledge-coverage.md for any measured change and say what is still unverified."],
        "status": [
            "`agtoosa spec EPIC-002` lists the open boxes and `agtoosa ledger` shows measured capabilities.",
            "docs/knowledge-coverage.md says what is measured, limited and not done; report the gaps.",
            "Name the one next engine step with a measurable claim, and /ag-plan, /ag-build or /ag-ship for it.",
        ],
        "source": "docs/specs/epic-002-measured-parity-and-knowledge-coverage.md",
    },
    "product": {
        "what": "Build the next product specs from the Master-Plan queue.",
        "plan": ["Take the next row of docs/Master-Plan.md (`agtoosa next dry`) and write or open its spec."],
        "build": ["One task at a time with `agtoosa build DEV-n --done --test ...`; keep the CLI wrapper thin."],
        "ship": ["Move the row out of the queue and note it as delivered in docs/Master-Plan.md."],
        "status": ["Report the plan, its health and the one next step from docs/Master-Plan.md."],
        "source": "docs/Master-Plan.md",
    },
}

OVERRIDE = re.compile(r"\b(engine|internal|logic)\b", re.I)


class TrackError(ValueError):
    pass


def is_agtoosa_repo(root: Path) -> bool:
    """True only for a checkout of Agtoosa itself: its pyproject and engine package are both present."""
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file() or not (root / "agtoosa" / "graph").is_dir():
        return False
    return re.search(r'^name\s*=\s*"agtoosa"\s*$', pyproject.read_text(encoding="utf-8", errors="ignore"), re.M) is not None


def stored_track(root: Path) -> str:
    try:
        data = json.loads((root / CONFIG).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    value = data.get("track") if isinstance(data, dict) else ""
    return value if value in TRACKS else ""


def current(root: Path) -> Dict[str, Any]:
    if not is_agtoosa_repo(root):
        return {"track": DEFAULT_TRACK, "dogfood": False, "source": "not the Agtoosa repository"}
    chosen = stored_track(root)
    return {"track": chosen or DEFAULT_TRACK, "dogfood": True,
            "source": "set with `agtoosa track`" if chosen else f"default ({DEFAULT_TRACK}); switch with `agtoosa track engine`"}


def set_track(root: Path, track: str) -> Dict[str, Any]:
    if not is_agtoosa_repo(root):
        raise TrackError("tracks apply only inside the Agtoosa repository")
    path = root / CONFIG
    if track == "auto":
        if path.exists():
            path.unlink()
        return current(root)
    if track not in TRACKS:
        raise TrackError(f"track must be one of {', '.join(TRACKS)} or auto")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"track": track}, indent=2) + "\n", encoding="utf-8")
    return current(root)


def request_track(root: Path, request: str) -> str:
    """Track for one request: words like 'engine' or 'internal logic' win over the stored setting."""
    state = current(root)
    if state["dogfood"] and OVERRIDE.search(request or ""):
        return "engine"
    return state["track"]


def guidance(track: str) -> Dict[str, Any]:
    if track not in RULES:
        raise TrackError(f"unknown track '{track}'")
    return {"track": track, **RULES[track]}
