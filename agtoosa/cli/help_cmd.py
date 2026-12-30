"""Six commands up front, everything else one step away (DEV-290)."""

from pathlib import Path
from typing import Any, Dict, Iterable, List

from agtoosa.graph.store import GraphStore
from agtoosa.workflow import plan_overview, project_state, start

SIX = (
    ("onboard", "Set up this repository"),
    ("spec", "Write and approve what you want built"),
    ("next", "Do the one next step"),
    ("query", "Ask about the code"),
    ("status", "See where the project stands"),
    ("ship", "Check finished work and release it"),
)

GROUPS = {
    "Graph": ("graph", "query", "build", "review", "audit", "wiki", "c4", "refactor", "investigate", "content", "ingest",
              "add", "extract", "arch-map", "freshness", "scan", "context", "synthesize", "attest", "telemetry", "drift",
              "deps", "structure", "typecheck", "integrity", "parity", "benchmark", "sbom", "redact"),
    "Specs": ("spec", "task", "test", "qa", "debug", "verify", "evidence", "ledger", "checkpoint", "ship", "revert",
              "decide", "override", "policy", "compliance", "constitution", "baseline", "interchange", "import", "contracts", "proof", "scenario",
              "product-truth"),
    "Plan": ("next", "status", "plan", "release", "goal", "init", "track", "tracker", "maintainer", "maintenance", "economics", "budget"),
    "Agents": ("queue", "live-status", "handoff", "capsule", "lane", "roles", "guard", "hook", "agent-init", "autopilot", "setup",
               "agent-memory", "skill", "skills", "mcp", "adapters", "addons", "registry", "catalog", "sandbox", "ci", "logs"),
}
ADMIN = "Admin"


def short_help() -> str:
    lines = ["usage: agtoosa [-C DIR] <command>", ""]
    lines += [f"  {name:<9} {what}" for name, what in SIX]
    lines += ["", "All other commands: agtoosa help all"]
    return "\n".join(lines)


def grouped(names: Iterable[str]) -> List[str]:
    """Every registered command under one heading; anything unlisted is Admin."""
    remaining = sorted(set(names))
    lines: List[str] = []
    for heading, members in GROUPS.items():
        present = [name for name in remaining if name in members]
        remaining = [name for name in remaining if name not in members]
        lines += [heading, "  " + " ".join(present), ""]
    lines += [ADMIN, "  " + " ".join(remaining), ""]
    return lines


def full_help(names: Iterable[str]) -> str:
    return "\n".join(["All commands. Run 'agtoosa <command> --help' for its options.", ""] + grouped(names)).rstrip()


def cmd_first_screen(workspace_root: Path) -> int:
    """Bare ``agtoosa``: where the project is and at most two next steps."""
    store = project_state.open_store(workspace_root)
    if isinstance(store, GraphStore):
        from agtoosa.workflow import auto_refresh
        auto_refresh.refresh_for_read(workspace_root, store, announce=False)
    snap = project_state.snapshot(workspace_root, store)
    print(start.state_line(snap))
    for step in start.next_steps(snap):
        print(f"  {step}")
    print("  agtoosa --help")
    return 0


def print_next_notes(args: Any, snap: Dict[str, Any]) -> None:
    """The one advanced command a finding needs, and the method when asked for."""
    finding = start.advised_command(snap)
    command = " ".join((snap.get("next") or {}).get("command") or [])
    if finding and finding[1] != command:
        print(f"   {finding[0]} Run: {finding[1]}\n")
    if getattr(args, "explain", False):
        print("   How this was chosen: work in progress first, then the Master-Plan queue; inside a wave the story")
        print("   with the longest chain of dependent work goes first. The phase follows from the spec's tasks,")
        print(f"   approval and last review. Plan health score: {(snap.get('plan') or {}).get('score')}.\n")


def print_status_notes(args: Any, workspace_root: Path) -> None:
    snap = project_state.snapshot(workspace_root)
    plan_line = plan_overview.summary_line(plan_overview.overview(workspace_root))
    if plan_line:
        print(f"\n{plan_line}\nNext step: {start.state_line(snap)}")
    finding = start.advised_command(snap)
    if finding:
        print(f"\n{finding[0]} Run: {finding[1]}")
    if getattr(args, "explain", False):
        print("\n".join([""] + forecast_method(workspace_root)))


def forecast_method(workspace_root: Path) -> List[str]:
    lines = ["How finish dates are worked out: a seeded Monte Carlo simulation over past",
             "actual-to-estimate ratios, on top of the critical path."]
    try:
        from agtoosa.workflow import plan_forecast, plan_sync
        result = plan_forecast.forecast(plan_sync.pl.load(workspace_root))
    except Exception:
        return lines + ["No plan to forecast yet."]
    if result.get("insufficient_history"):
        return lines + [str(result.get("message"))]
    return lines + [f"Samples: {result.get('sample_size')}, rounds: {result.get('rounds')}, "
                    f"50% by {result.get('finish_50')}, 80% by {result.get('finish_80')}."]


def print_query_method(pack: Any) -> None:
    print("\nHow this was chosen: PageRank combined with the query match ranks the code (a ranking, not proof")
    print("of relevance); a greedy submodular selection then fills the token budget.")
    print(f"Strategy: {pack.strategy}. Tokens: {pack.tokens_used}/{pack.budget_tokens}. "
          f"Nodes: {pack.nodes_included}. Certified ratio for this pack: {pack.certified_ratio:.2f}.")
