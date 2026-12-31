"""Review, repair and refactoring tools."""

import json
from typing import Any, Dict

from agtoosa.mcp.tools import ToolContext


def suggest_cycle_decoupling(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.refactor.decoupler import CycleDecouplerEngine
    engine = CycleDecouplerEngine(ctx.store, ctx.workspace_root)
    report = engine.analyze_cycles()
    return json.dumps(report.to_dict(), indent=2)


def detect_dead_code(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.refactor.dead_code import DeadCodePruner
    min_confidence = args.get("min_confidence", "low")
    pruner = DeadCodePruner(ctx.store, ctx.workspace_root)
    report = pruner.analyze(min_confidence=min_confidence)
    return json.dumps(report.to_dict(), indent=2)


def auto_repair_pr(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.repair.agent import PRAgentRepairEngine
    engine = PRAgentRepairEngine(ctx.store, ctx.workspace_root)
    dry_run = args.get("dry_run", True)
    base_ref = args.get("base_ref")
    issues = engine.diagnose(base_ref=base_ref)
    repairs = []
    for issue in issues:
        plan = engine.synthesize_repair(issue)
        if plan:
            res = engine.apply_and_verify(plan, dry_run=dry_run)
            repairs.append({
                "issue": issue.to_dict(),
                "plan": plan.to_dict(),
                "result": res
            })
    return json.dumps({
        "status": "clean" if not issues else ("dry_run" if dry_run else "repaired"),
        "total_issues": len(issues),
        "repairs": repairs
    }, indent=2)


def get_socratic_audit(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.review.socratic_audit import SocraticAuditEngine
    engine = SocraticAuditEngine(ctx.store, ctx.workspace_root)
    generate_blueprints = args.get("generate_blueprints", True)
    report_data = engine.run_full_audit(generate_blueprints=generate_blueprints)
    return json.dumps(report_data, indent=2)
