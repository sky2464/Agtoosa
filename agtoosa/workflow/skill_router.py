"""Deterministic skill routing with priorities, fallback and catalog governance (DEV-214).

Routing is a pure function of the request text and the catalog: no model, no randomness. Each skill has
trigger phrases and an integer priority. The winner is chosen by (priority, number of distinct triggers
matched, longest trigger matched, name), so the same input always routes the same way, and ``explain``
shows every candidate and why one beat another. With no match the catalog's fallback skill is used and
the result says it was a fallback.

Built-in routes cover the workflow skills; a project can add or change routes in ``.agtoosa/skills.yml``.
"""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.security import policy as pol
from agtoosa.workflow import intent as it
from agtoosa.workflow import workflow_skills as ws

CONFIG = Path(".agtoosa") / "skills.yml"
DEFAULT_FALLBACK = "ag"

BUILTIN: Dict[str, Dict[str, Any]] = {
    "agtoosa-explore": {"priority": 10, "triggers": ["where is", "find", "search", "explain", "who calls", "depends on", "trace",
                                                     "blast radius", "impact", "understand"]},
    "agtoosa-review": {"priority": 20, "triggers": ["review", "check my change", "before commit", "cycle", "layer", "guard", "ci gate",
                                                    "pull request"]},
    "ag-plan": {"priority": 25, "triggers": ["plan this", "plan a", "new feature", "write a spec", "start a project", "set up the project",
                                                  "init", "add a feature"]},
    "ag-build": {"priority": 25, "triggers": ["build this", "build the next", "implement", "work on", "next task", "keep going"]},
    "ag-ship": {"priority": 25, "triggers": ["ship", "release", "ready to ship", "changelog", "retro", "deploy"]},
    "ag-handoff": {"priority": 25, "triggers": ["hand off", "handoff", "hand off session", "save session", "end session", "clear session", "clear context", "new session", "resume later"]},
    "ag-status": {"priority": 25, "triggers": ["status", "plan health", "master plan", "project health", "review the plan", "review the master plan"]},
    "ag": {"priority": 5, "triggers": ["what next", "what's next", "where was i", "what should i do", "next step", "next", "naxt",
                                       "ag-next", "agtoosa next", "spec", "acceptance criteria", "requirements", "user story", "approve"]},
    "agtoosa-refactor": {"priority": 20, "triggers": ["refactor", "rename", "dead code", "clean up", "rollback", "extract function"]},
    "agtoosa-architecture": {"priority": 15, "triggers": ["architecture", "diagram", "c4", "module boundaries", "design doc"]},
}
KEYS = {"priority", "triggers", "fallback", "status", "replaced_by", "description", "owner"}


class RouterError(ValueError):
    pass


def load_catalog(root: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    cat = {n: {"status": "active", "fallback": None, "replaced_by": None, "owner": "agtoosa", "source": "builtin", **v}
           for n, v in BUILTIN.items()}
    for old, new in ws.REMOVED.items():  # a project file may still name these; they lead to what replaced them
        cat[old] = {"priority": 0, "triggers": [], "status": "deprecated", "fallback": new, "replaced_by": new,
                    "owner": "agtoosa", "source": "builtin"}
    for w in ws.WORKFLOWS + ws.OPTIONAL_WORKFLOWS:
        cat.setdefault(w.name, {"priority": 0, "triggers": [], "status": "active", "fallback": None, "replaced_by": None,
                                "owner": "agtoosa", "source": "builtin"})
        cat[w.name]["description"] = w.description
    path = (root / CONFIG) if root else None
    if path and path.is_file():
        try:
            data = pol.parse_yaml(path.read_text(encoding="utf-8"))
        except pol.PolicyError as exc:
            raise RouterError(f"{CONFIG}: {exc}") from exc
        for name, spec in (data.get("skills") or {}).items():
            if not isinstance(spec, dict) or set(spec) - KEYS:
                raise RouterError(f"{CONFIG}: skill '{name}' has unknown keys {sorted(set(spec) - KEYS) if isinstance(spec, dict) else ''}")
            entry = cat.setdefault(name, {"priority": 0, "triggers": [], "status": "active", "fallback": None, "replaced_by": None,
                                          "owner": "project", "source": "project", "description": ""})
            entry.update({k: v for k, v in spec.items()})
            entry["source"] = "project" if name not in BUILTIN and name not in ws.REMOVED else "builtin+project"
            if not isinstance(entry["priority"], int) or not isinstance(entry["triggers"], list):
                raise RouterError(f"{CONFIG}: skill '{name}' needs an integer priority and a triggers list")
        if data.get("default_fallback"):
            cat["__default_fallback__"] = {"name": str(data["default_fallback"])}
    return cat


def _fallback_name(cat: Dict[str, Dict[str, Any]]) -> str:
    return cat.get("__default_fallback__", {}).get("name", DEFAULT_FALLBACK)


def _matches(skill: Dict[str, Any], text: str) -> List[str]:
    return sorted(t for t in skill.get("triggers", []) if re.search(rf"(?<![a-z0-9]){re.escape(str(t).lower())}(?![a-z0-9])", text))


COMMAND = re.compile(r"^[/$]?(ag[- ]ship|(?:/|\$)ag(?:-[a-z]+)?|ag-[a-z]+|agtoosa-[a-z-]+)(?![a-z0-9-])")
COMMAND_EFFECTS = {"ag-ship": (it.READ, it.RELEASE), "ag-build": (it.READ, it.EDIT), "ag-plan": (it.READ, it.PLAN)}


def _command(cat: Dict[str, Dict[str, Any]], low: str) -> Optional[str]:
    """The skill a typed command names. ``/ag ship`` is the spelling of ``/ag-ship`` with a space."""
    if low.startswith(("/ag ship", "$ag ship", "ag ship")) and (low + " ")[low.index("ship") + 4] == " ":
        return "ag-ship"
    found = COMMAND.search(low)
    name = found.group(1).lstrip("/$").replace("ag ship", "ag-ship") if found else ""
    typed = low[:1] in "/$" or name.startswith(("ag-", "agtoosa-"))
    return name if typed and name in cat else None


def _decision(low: str, skill: str, command: Optional[str]) -> Dict[str, Any]:
    """What the request allows. A trigger match never adds to it; a typed command that is switched on does."""
    found = it.classify(low).to_dict()
    if command:
        effects = COMMAND_EFFECTS.get(skill, (it.READ,)) if skill == command or command in ws.REMOVED else (it.READ,)
        if re.search(r"--(?:status|dry-run|verify|explain)\b", low):
            effects = (it.READ,)
        found.update(kind="command", effects=list(effects), reason="typed command", uncertain=False, question="")
    return found


def route(root: Optional[Path], text: str) -> Dict[str, Any]:
    cat = load_catalog(root)
    low = " ".join(text.lower().split())
    candidates = []
    command = _command(cat, low)
    if command and cat[command]["status"] != "off":
        candidates.append({"skill": command, "priority": cat[command]["priority"], "matched": [command],
                           "status": cat[command]["status"], "key": (float("-inf"), 0, 0, command)})
    for name, spec in sorted(cat.items()):
        if name.startswith("__") or spec["status"] == "off" or name == command:
            continue
        hit = _matches(spec, low)
        if hit:
            candidates.append({"skill": name, "priority": spec["priority"], "matched": hit, "status": spec["status"],
                               "key": (-spec["priority"], -len(hit), -max(len(h) for h in hit), name)})
    candidates.sort(key=lambda c: c["key"])
    note = ""
    chosen = candidates[0] if candidates else None
    skill = chosen["skill"] if chosen else None
    via = "match"
    seen = set()
    while skill and cat[skill]["status"] == "deprecated":
        if skill in seen or not cat[skill].get("replaced_by") or cat[skill]["replaced_by"] not in cat:
            note = f"{skill} is deprecated and has no usable replacement"
            skill = None
            break
        seen.add(skill)
        note = (note + "; " if note else "") + f"{skill} is deprecated, using {cat[skill]['replaced_by']}"
        skill, via = cat[skill]["replaced_by"], "replacement"
    if skill is None:
        skill, via = _fallback_name(cat), "fallback"
        hops = set()
        while skill in cat and cat[skill]["status"] != "active" and cat[skill].get("fallback") and skill not in hops:
            hops.add(skill)
            skill = cat[skill]["fallback"]
    out_c = [{k: v for k, v in c.items() if k != "key"} for c in candidates]
    why = (f"{len(candidates)} candidate(s); winner by priority, then distinct triggers, then longest trigger, then name"
           if candidates else "no trigger matched")
    optional = {w.name for w in ws.OPTIONAL_WORKFLOWS}
    install = ws.ADVANCED_INSTALL if root and skill in optional and not ws.is_installed(root, skill) else ""
    return {"skill": skill, "via": via, "note": note, "candidates": out_c, "why": why, "install": install,
            "intent": _decision(low, skill, command)}


def check(root: Optional[Path]) -> List[Dict[str, str]]:
    """Catalog governance problems. level: error blocks, warn advises."""
    cat = {k: v for k, v in load_catalog(root).items() if not k.startswith("__")}
    problems: List[Dict[str, str]] = []

    def add(level: str, msg: str) -> None:
        problems.append({"level": level, "message": msg})

    for name, s in sorted(cat.items()):
        if s["status"] not in ("active", "deprecated", "off"):
            add("error", f"{name}: status must be active, deprecated or off")
        if s["status"] == "deprecated" and not (s.get("replaced_by") in cat):
            add("error", f"{name}: deprecated without a valid replaced_by")
        if s.get("fallback") and s["fallback"] not in cat:
            add("error", f"{name}: fallback '{s['fallback']}' is not in the catalog")
        if s["status"] == "active" and not s["triggers"] and s["source"] != "builtin":
            add("warn", f"{name}: no triggers, so it can only be chosen as a fallback")
        if s.get("description") is not None and s["source"] != "builtin" and not s.get("description"):
            add("warn", f"{name}: no description")
        if len(str(s.get("description") or "")) > ws.MAX_DESCRIPTION_CHARS:
            add("error", f"{name}: description over {ws.MAX_DESCRIPTION_CHARS} chars")
        seen, cur = set(), name
        while cat.get(cur, {}).get("fallback"):
            if cur in seen:
                add("error", f"{name}: fallback cycle")
                break
            seen.add(cur)
            cur = cat[cur]["fallback"]
    if _fallback_name(load_catalog(root)) not in cat:
        add("error", f"default fallback '{_fallback_name(load_catalog(root))}' is not in the catalog")
    names = sorted(n for n, s in cat.items() if s["status"] == "active")
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            shared = set(map(str, cat[a]["triggers"])) & set(map(str, cat[b]["triggers"]))
            if shared and cat[a]["priority"] == cat[b]["priority"]:
                add("warn", f"{a} and {b} share trigger(s) {sorted(shared)} at the same priority; the name decides, so set priorities")
    return problems
