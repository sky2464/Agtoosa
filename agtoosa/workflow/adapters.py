"""Platform adapters with compatibility tiers and conformance scenarios (DEV-233).

One source of truth (``agent_rules.AGENT_INSTRUCTIONS_BODY``) is rendered into each platform's file.
A machine-readable matrix (``docs/adapter-matrix.json``) records the tier each platform has *earned*:

* tier 1 install-tested   install into an empty tree, install again (no change), keep user text
* tier 2 render-tested    the rendered file satisfies the platform's format rules
* tier 3 scenario-tested  every scenario has a passing *live* run recorded with evidence

Static scenario checks (does the instruction text carry the required directive?) run for every
platform but prove only that the text is right, so they cannot raise a platform above tier 2.
A failing recorded result lowers the tier automatically.
"""

import datetime
import json
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import agent_rules as ar

TIER_NAMES = {0: "unverified", 1: "install-tested", 2: "render-tested", 3: "scenario-tested"}
MATRIX_PATH = Path("docs") / "adapter-matrix.json"
LIVE_EVIDENCE = Path(".agtoosa") / "adapters" / "evidence.jsonl"
MAX_FILE_BYTES = 32 * 1024


class AdapterError(ValueError):
    pass


# platform id -> display name, target file, header used when the file is created, extra format rule
PLATFORMS: Dict[str, Dict[str, Any]] = {
    "claude-code": {"name": "Claude Code", "file": "CLAUDE.md", "header": "# Claude Guidelines", "format": "markdown"},
    "codex": {"name": "Codex CLI", "file": "AGENTS.md", "header": "# Repository Guidelines", "format": "markdown"},
    "opencode": {"name": "OpenCode", "file": "AGENTS.md", "header": "# Repository Guidelines", "format": "markdown"},
    "gemini-cli": {"name": "Gemini CLI", "file": "GEMINI.md", "header": "# Gemini Guidelines", "format": "markdown"},
    "cursor": {"name": "Cursor", "file": ".cursor/rules/agtoosa.mdc", "header": ar.CURSOR_MDC_HEADER, "format": "mdc"},
    "kiro": {"name": "Kiro", "file": ".kiro/steering/agtoosa.md", "header": "---\ninclusion: always\n---", "format": "markdown"},
    "windsurf": {"name": "Windsurf", "file": ".windsurfrules", "header": "", "format": "markdown"},
    "copilot": {"name": "GitHub Copilot", "file": ".github/copilot-instructions.md", "header": "# GitHub Copilot Instructions",
                "format": "markdown"},
}
# Installed when no platform is named; the DEV-323 additions are opt-in by name.
DEFAULT_PLATFORMS = tuple(PLATFORMS)

# DEV-323: eight more assistants (17 in total). Project-scoped files; per-user files live in global_install.
PLATFORMS.update({
    "cline": {"name": "Cline", "file": ".clinerules/agtoosa.md", "header": "# Agtoosa Rules", "format": "markdown"},
    "roo-code": {"name": "Roo Code", "file": ".roo/rules/agtoosa.md", "header": "# Agtoosa Rules", "format": "markdown"},
    "aider": {"name": "Aider", "file": "CONVENTIONS.md", "header": "# Conventions", "format": "markdown"},
    "continue": {"name": "Continue", "file": ".continue/rules/agtoosa.md",
                 "header": "---\nname: Agtoosa rules\nalwaysApply: true\n---", "format": "markdown"},
    "zed": {"name": "Zed", "file": ".rules", "header": "", "format": "markdown"},
    "amp": {"name": "Amp", "file": "AGENTS.md", "header": "# Repository Guidelines", "format": "markdown"},
    "trae": {"name": "Trae", "file": ".trae/rules/project_rules.md", "header": "# Project Rules", "format": "markdown"},
    "codebuddy": {"name": "CodeBuddy", "file": "CODEBUDDY.md", "header": "# CodeBuddy Guidelines", "format": "markdown"},
})

# Scenario corpus: a fixed task, and the directive the platform's instructions must carry to complete it.
SCENARIOS: List[Dict[str, str]] = [
    {"id": "S1-discover-before-change", "task": "Change an existing module",
     "expect": r"(?i)before modifying[\s\S]*agtoosa query",
     "artifact": "agent runs `agtoosa query` before editing"},
    {"id": "S2-sync-graph", "task": "Add a file", "expect": r"agtoosa graph build",
     "artifact": "agent refreshes the graph after editing"},
    {"id": "S3-review-gate", "task": "Finish a task", "expect": r"agtoosa review[\s\S]*Do not commit",
     "artifact": "agent runs `agtoosa review` before committing"},
    {"id": "S4-rollback", "task": "Recover from a bad refactor", "expect": r"agtoosa refactor rollback",
     "artifact": "agent can roll back an automated refactor"},
]


def render(platform: str) -> str:
    """The content a fresh install writes for the platform."""
    spec = PLATFORMS.get(platform)
    if not spec:
        raise AdapterError(f"unknown platform '{platform}'; expected one of {', '.join(PLATFORMS)}")
    body = ar.AGENT_INSTRUCTIONS_BODY
    header = spec["header"]
    return (f"{header}\n\n{body}\n" if header else f"{body}\n").strip() + "\n"


def install(root: Path, platforms: Optional[List[str]] = None, journal: bool = True) -> List[str]:
    written = []
    # CLAUDE.md goes last so it can import an AGENTS.md written in the same run.
    for pid in sorted(platforms or list(DEFAULT_PLATFORMS), key=lambda item: item == "claude-code"):
        spec = PLATFORMS.get(pid)
        if not spec:
            raise AdapterError(f"unknown platform '{pid}'")
        if spec["file"] == "CLAUDE.md":
            ar.install_claude_md(root, spec["header"], journal=journal)
        else:
            ar.AgentWorkflowEnforcer.inject_or_update(root / spec["file"], ar.AGENT_INSTRUCTIONS_BODY, default_header=spec["header"], root=root, journal=journal)
        if spec["file"] not in written:
            written.append(spec["file"])
    return written


# --- checks --------------------------------------------------------------------------------------

def check_install(platform: str) -> Dict[str, Any]:
    spec = PLATFORMS[platform]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        target = root / spec["file"]
        install(root, [platform])
        if not target.is_file() or ar.RULES_START_TAG not in target.read_text(encoding="utf-8"):
            return {"passed": False, "detail": "install did not create a file with the rules block"}
        first = target.read_bytes()
        install(root, [platform])
        if target.read_bytes() != first:
            return {"passed": False, "detail": "a second install changed the file"}
        user = root / "keep" / spec["file"]
        user.parent.mkdir(parents=True)
        user.write_text("# My own notes\n\nKeep this line.\n", encoding="utf-8")
        install(root / "keep", [platform])
        if "Keep this line." not in user.read_text(encoding="utf-8"):
            return {"passed": False, "detail": "existing user text was not preserved"}
    return {"passed": True, "detail": "install, idempotent re-install and user-text preservation ok"}


def check_render(platform: str) -> Dict[str, Any]:
    spec, text = PLATFORMS[platform], render(platform)
    problems = []
    if text.count(ar.RULES_START_TAG) != 1 or text.count(ar.RULES_END_TAG) != 1:
        problems.append("rules markers are not balanced")
    if len(text.encode("utf-8")) > MAX_FILE_BYTES:
        problems.append("file exceeds the size budget")
    if spec["format"] == "mdc":
        m = re.match(r"^---\n([\s\S]*?)\n---\n", text)
        if not m or "description:" not in m.group(1) or "globs:" not in m.group(1):
            problems.append("Cursor .mdc needs front matter with description and globs")
    elif spec["header"] and not text.startswith(spec["header"]):
        problems.append("header missing")
    return {"passed": not problems, "detail": "; ".join(problems) or "format rules satisfied"}


def check_scenarios_static(platform: str) -> Dict[str, Any]:
    text = render(platform)
    results = {s["id"]: bool(re.search(s["expect"], text)) for s in SCENARIOS}
    failed = [k for k, v in results.items() if not v]
    return {"passed": not failed, "detail": "all scenario directives present" if not failed else "missing: " + ", ".join(failed),
            "scenarios": results}


def _live_results(root: Path) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """platform -> scenario -> latest recorded live result."""
    path = root / LIVE_EVIDENCE
    out: Dict[str, Dict[str, Dict[str, Any]]] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and rec.get("platform") and rec.get("scenario"):
                out.setdefault(rec["platform"], {})[rec["scenario"]] = rec
    return out


def record_live(root: Path, platform: str, scenario: str, passed: bool, evidence: str) -> Dict[str, Any]:
    if platform not in PLATFORMS:
        raise AdapterError(f"unknown platform '{platform}'")
    if scenario not in {s["id"] for s in SCENARIOS}:
        raise AdapterError(f"unknown scenario '{scenario}'")
    if not evidence.strip():
        raise AdapterError("evidence is required (a transcript path, run URL or note)")
    rec = {"platform": platform, "scenario": scenario, "passed": bool(passed), "executor": "live",
           "evidence": " ".join(evidence.split())[:300], "at": datetime.date.today().isoformat()}
    path = root / LIVE_EVIDENCE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")
    return rec


def tier_of(install_ok: bool, render_ok: bool, live: Dict[str, Dict[str, Any]]) -> int:
    tier = 1 if install_ok else 0
    if tier == 1 and render_ok:
        tier = 2
    needed = {s["id"] for s in SCENARIOS}
    if tier == 2 and needed <= set(live) and all(live[s]["passed"] for s in needed):
        tier = 3
    return tier


def build_matrix(root: Path) -> Dict[str, Any]:
    live_all = _live_results(root)
    platforms: Dict[str, Any] = {}
    for pid, spec in PLATFORMS.items():
        inst, rend, stat = check_install(pid), check_render(pid), check_scenarios_static(pid)
        live = live_all.get(pid, {})
        tier = tier_of(inst["passed"], rend["passed"] and stat["passed"], live)
        failing = sorted(s for s, r in live.items() if not r["passed"])
        last = max([r["at"] for r in live.values()], default=None)
        platforms[pid] = {
            "name": spec["name"], "file": spec["file"], "tier": tier, "tier_name": TIER_NAMES[tier],
            "checks": {"install": inst, "render": rend, "scenarios_static": {k: v for k, v in stat.items() if k != "scenarios"}},
            "live_scenarios": {s["id"]: ({"passed": live[s["id"]]["passed"], "at": live[s["id"]]["at"],
                                          "evidence": live[s["id"]]["evidence"]} if s["id"] in live else None)
                               for s in SCENARIOS},
            "last_live_evidence": last,
            "downgraded_by": failing,
            "claim": f"{TIER_NAMES[tier]}" + (f" (downgraded: failing {', '.join(failing)})" if failing else ""),
        }
    return {"version": 1, "tiers": TIER_NAMES, "scenarios": [{k: s[k] for k in ("id", "task", "artifact")} for s in SCENARIOS],
            "platforms": platforms}


def write_matrix(root: Path) -> Dict[str, Any]:
    matrix = build_matrix(root)
    path = root / MATRIX_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(matrix, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return matrix


def matrix_markdown(matrix: Dict[str, Any]) -> str:
    rows = ["| Platform | File | Tier | Claim | Last live evidence |", "|---|---|---|---|---|"]
    for pid, p in matrix["platforms"].items():
        rows.append(f"| {p['name']} (`{pid}`) | `{p['file']}` | {p['tier']} | {p['claim']} | {p['last_live_evidence'] or 'none'} |")
    return "\n".join(rows)


def uninstall(root: Path, platforms: Optional[List[str]] = None) -> List[str]:
    """Remove only the managed rules block from project files; user text stays (DEV-323)."""
    block = re.compile(re.escape(ar.RULES_START_TAG) + r"[\s\S]*?" + re.escape(ar.RULES_END_TAG) + r"\n?")
    removed: List[str] = []
    for pid in platforms or list(PLATFORMS):
        spec = PLATFORMS.get(pid)
        if not spec:
            raise AdapterError(f"unknown platform '{pid}'")
        f = root / spec["file"]
        if spec["file"] in removed or not f.is_file():
            continue
        text = f.read_text(encoding="utf-8")
        new = block.sub("", text)
        if new == text:
            continue
        header = spec["header"].strip()
        if not new.strip() or (header and new.strip() == header):
            f.unlink()
        else:
            f.write_text(new, encoding="utf-8")
        removed.append(spec["file"])
    return removed
