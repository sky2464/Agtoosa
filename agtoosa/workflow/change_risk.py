"""How much care one change needs: Quick, Standard, Advanced or Critical (DEV-411).

The level comes from what the change touches and what is known about it, never from how clear or long the
request was. Missing evidence raises the level, a project minimum can only raise it, and no level removes the
independent gates.
"""

import re
from dataclasses import asdict, dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple

LEVELS = ("quick", "standard", "advanced", "critical")
ALWAYS = ("architecture_review", "independent_ci", "authorization_for_external_effects")
CHECKS = {"quick": ("related_tests",), "standard": ("related_tests", "acceptance_criteria"),
          "advanced": ("related_tests", "acceptance_criteria", "interview", "spec", "impact_analysis"),
          "critical": ("related_tests", "acceptance_criteria", "interview", "spec", "impact_analysis", "full_tests", "person_decision")}
SENSITIVE = re.compile(r"(?:^|[/_.\- ])(auth\w*|permissions?|access[_ -]?control|security|secrets?|tokens?|passwords?|login|"
                       r"credentials?|crypto\w*|payments?|billing)(?=$|[/_.\- ])", re.IGNORECASE)
DESTRUCTIVE = re.compile(
    r"\b(?:drop|destroy|wipe|purge|truncate"
    r"|(?:delete|remove|erase) (?:all|every)(?: [\w'-]+){0,3}? (?:data|records?|users?|databases?|tables?|rows?|files?|accounts?|backups?|history)"
    r"|(?:delete|erase) (?:the|my|our)(?: [\w'-]+){0,2}? (?:data|records|database|tables?|users|accounts|backups?|history))\b",
    re.IGNORECASE)
MIGRATION = re.compile(r"(?:migrat\w*|schema|database|\.sql\b|\.prisma\b)", re.IGNORECASE)
CONTRACT = re.compile(r"(?:^|/)(?:cli/commands|mcp|api|contracts?|public)(?:/|\.|$)|\.proto$|openapi", re.IGNORECASE)
WORDING = re.compile(r"\b(?:label|text|copy|wording|typo|colou?r|spacing|title|caption|tooltip|button)\b", re.IGNORECASE)
SHARED_CONSUMERS = 5


@dataclass(frozen=True)
class Risk:
    level: str
    reasons: Tuple[str, ...]
    checks: Tuple[str, ...]
    direct_edit: bool  # False while a scope decision is still open

    def to_dict(self) -> Dict[str, Any]:
        return {**asdict(self), "reasons": list(self.reasons), "checks": list(self.checks)}


def assess(request: str = "", *, files: Iterable[str] = (), intent_kind: str = "edit", consumers: Optional[int] = None,
           graph_current: bool = False, covered: bool = False, reversible: bool = True, minimum: str = "",
           open_constraints: Iterable[str] = (), conflicts: Iterable[str] = ()) -> Risk:
    """The level and why. Unknown ``consumers``, a stale graph or no coverage each rule out Quick."""
    if minimum and minimum not in LEVELS:
        raise ValueError(f"minimum must be one of: {', '.join(LEVELS)}")
    paths = [f.replace("\\", "/") for f in files]
    level, reasons = 0, []

    def raise_to(name: str, reason: str) -> None:
        nonlocal level
        level = max(level, LEVELS.index(name))
        reasons.append(reason)

    sensitive = [p for p in paths if SENSITIVE.search(p)]
    if sensitive or SENSITIVE.search(request):
        raise_to("critical", f"sensitive area: {sensitive[0] if sensitive else 'named in the request'}")
    if DESTRUCTIVE.search(request) or not reversible:
        raise_to("critical", "destructive or not reversible")
    if MIGRATION.search(request) or any(MIGRATION.search(p) for p in paths):
        raise_to("advanced", "data schema or migration")
    if any(CONTRACT.search(p) for p in paths) or (consumers or 0) >= SHARED_CONSUMERS:
        raise_to("advanced", "shared contract")
    if graph_current is not True or consumers is None:
        raise_to("standard", "impact evidence is missing or stale")
    if not covered:
        raise_to("standard", "no test is linked to the change")
    if len(paths) != 1 or not (WORDING.search(request) or paths[0].endswith((".md", ".css"))):
        raise_to("standard", "more than a small isolated edit")
    blockers = [f"unresolved: {c}" for c in open_constraints] + [f"conflicts with: {c}" for c in conflicts]
    if intent_kind == "plan":
        blockers.append("a plan was asked for")
    for blocker in blockers:
        raise_to("standard", blocker)
    if minimum:
        if LEVELS.index(minimum) > level:
            raise_to(minimum, "project policy minimum")
    name = LEVELS[level]
    checks = CHECKS[name] + ALWAYS
    if intent_kind == "plan" and "interview" not in checks:
        checks = ("interview", "spec") + checks
    return Risk(name, tuple(reasons) or ("small isolated edit with linked tests",), checks, not blockers)
