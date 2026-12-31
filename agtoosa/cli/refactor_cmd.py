"""CLI commands for autonomous architecture refactoring (DEV-019, DEV-020, DEV-022)."""

import json
from pathlib import Path
from typing import Any

from agtoosa.refactor.engine import RefactorEngine
from agtoosa.refactor.dead_code import format_dead_code_text, format_diffstat


def cmd_refactor_decouple(args: Any, workspace_root: Path) -> int:
    """Analyze cyclic dependencies and generate architectural decoupling blueprints."""
    from agtoosa.cli.graph_cmd import get_default_db_path
    from agtoosa.graph.store import GraphStore
    from agtoosa.refactor.decoupler import CycleDecouplerEngine

    db_path = get_default_db_path(workspace_root)
    if not db_path.exists():
        print("⚠️  Knowledge graph not found. Run 'agtoosa graph build' first.")
        return 1

    store = GraphStore(db_path)
    engine = CycleDecouplerEngine(store, workspace_root)
    report = engine.analyze_cycles()


    if getattr(args, "json", False):
        print(json.dumps(report.to_dict(), indent=2))
        return 0

    print(f"🔄 Automated Cycle Decoupler:")
    print(f"   • Total Cycles Detected: {report.total_cycles_detected}")

    if not report.strategies:
        print("\n   ✨ Zero cyclic dependencies detected in architecture graph! Graph is perfectly acyclic (DAG).")
        return 0

    print(f"\n   📋 Proposed Decoupling Blueprints ({len(report.strategies)}):")
    for idx, strat in enumerate(report.strategies, start=1):
        print(f"\n   [{idx}] Pattern: 💡 {strat.strategy_type}")
        print(f"       Cycle: {' ➔ '.join(strat.cycle)}")
        print(f"       Recommended Cut: {strat.cut_edge[0]} ➔ {strat.cut_edge[1]}")
        print(f"       Rationale: {strat.rationale}")
        print(f"       Steps:")
        for s in strat.refactor_steps:
            print(f"         {s}")
        print(f"\n       Generated Blueprint Stub:")
        for line in strat.generated_code_stub.splitlines():
            print(f"         {line}")

    if getattr(args, "apply", False) or getattr(args, "dry_run", False):
        dry_run = getattr(args, "dry_run", False)
        refactor_engine = RefactorEngine(workspace_root)
        plan = refactor_engine.create_decouple_plan(report.strategies[0])
        res = refactor_engine.apply_plan(plan, dry_run=dry_run)

        if dry_run:
            print("\n🔍 Dry Run Unified Diffs:")
            for path, diff in res.get("diffs", {}).items():
                print(f"--- {path} ---")
                print(diff)
        else:
            print(f"\n🚀 Applied decoupling plan ({res['files_affected']} file(s) created/modified)")
            print(f"   📦 Backup ID: {res['backup_id']} (use 'agtoosa refactor rollback {res['backup_id']}' to revert)")

    return 0


def cmd_refactor_dead_code(args: Any, workspace_root: Path) -> int:
    """Identify dead code / zombie symbols and generate safe deletion blueprints."""
    from agtoosa.cli.graph_cmd import get_default_db_path
    from agtoosa.graph.store import GraphStore
    from agtoosa.refactor.dead_code import DeadCodePruner

    db_path = get_default_db_path(workspace_root)
    from agtoosa.cli import output as out
    if not db_path.exists():
        if out.wants_machine_output(args):
            return out.tool_error(args, "dead-code", "knowledge graph not found; run 'agtoosa graph build'")
        print("⚠️  Knowledge graph not found. Run 'agtoosa graph build' first.")
        return 1

    store = GraphStore(db_path)
    min_confidence = getattr(args, "min_confidence", "low")
    verbose = getattr(args, "verbose", False)
    show_diff = getattr(args, "diff", False)
    pruner = DeadCodePruner(store, workspace_root)

    if getattr(args, "only", None):
        return _prune_one(args, workspace_root, store, show_diff)

    changes_files = getattr(args, "apply", False) or getattr(args, "dry_run", False)
    if changes_files and not out.wants_machine_output(args) and not getattr(args, "json", False):
        return _prune_dead_code(args, workspace_root, store, min_confidence, verbose, show_diff)

    report = pruner.analyze(min_confidence=min_confidence)

    if out.wants_machine_output(args):
        from agtoosa.core import findings as fd
        return out.run_with_receipt(args, workspace_root, store, fd.from_dead_code(report))

    if getattr(args, "json", False):
        print(json.dumps(report.to_dict(), indent=2))
        return 0

    print(format_dead_code_text(report, verbose=verbose))

    return 0


def _prune_one(args: Any, workspace_root: Path, store: Any, show_diff: bool) -> int:
    """Remove or preview one symbol, with the checks and confidence Studio uses (DEV-364)."""
    from agtoosa.refactor.prune import NO_TESTS, parse_symbol, run_prune

    as_json = getattr(args, "json", False)
    dry_run = getattr(args, "dry_run", False)
    confidence = getattr(args, "min_confidence", "low")
    try:
        if not (dry_run or getattr(args, "apply", False)):
            raise ValueError("--only needs --apply or --dry-run")
        only = parse_symbol(args.only)
        RefactorEngine(workspace_root)._safe_path(only[0])
        res = run_prune(workspace_root, store, min_confidence=confidence if confidence != "low" else "medium",
                        dry_run=dry_run, test_command=getattr(args, "test", None), only=only,
                        say=(lambda text: None) if as_json else print)
    except ValueError as exc:
        res = {"status": "stopped", "error": str(exc), "deleted": [], "kept": []}
    done = res["status"] in ("applied", "dry_run")
    if as_json:
        print(json.dumps(res, indent=2))
        return 0 if done else 1
    if not done:
        print(f"❌ Nothing was removed: {res['error']}")
        return 1
    names = ", ".join(f"{symbol['name']} ({symbol['path']})" for symbol in res["deleted"])
    if dry_run:
        print(f"🔍 Would remove {names}:")
        print("\n".join(res["diffs"].values()) if show_diff else format_diffstat(res["diffs"]))
        return 0
    print(f"🚀 Removed {names}")
    print("   🧪 Your tests pass." if res["tests"] == "passed" else f"   ⚠️  {NO_TESTS[0].upper()}{NO_TESTS[1:]}")
    print(f"   🔄 To rollback, run: agtoosa refactor rollback {res['backup_id']}")
    return 0


def _prune_dead_code(args: Any, workspace_root: Path, store: Any, min_confidence: str, verbose: bool, show_diff: bool) -> int:
    """Preview or apply the prune and say what was deleted, what was kept and why."""
    from agtoosa.refactor.prune import NO_TESTS, run_prune

    target_confidence = min_confidence if min_confidence != "low" else "high"
    res = run_prune(
        workspace_root, store, min_confidence=target_confidence, dry_run=getattr(args, "dry_run", False),
        test_command=getattr(args, "test", None), say=print,
        on_report=lambda report: print(format_dead_code_text(report, verbose=verbose)),
    )

    if res["status"] == "stopped":
        print(f"\n❌ Prune stopped: {res['error']}")
        return 1

    if res["status"] == "dry_run":
        print(f"\n🔍 Dry Run Preview: {res['files_affected']} file(s) would be modified ({len(res['deleted'])} symbols):")
        print(format_diffstat(res["diffs"]))

        if show_diff:
            print("\n📄 Full Unified Diffs:")
            for path, diff in res["diffs"].items():
                print(f"\n--- {path} ---")
                print(diff)
        else:
            print("\n💡 Tip: Pass --diff to inspect full unified patch diffs.")

        print("\n💡 Next Steps:")
        print("   • Inspect full patch diffs:   agtoosa refactor dead-code --dry-run --diff")
        print("   • Target specific confidence: agtoosa refactor dead-code --min-confidence high --dry-run")
        print("   • Apply safe pruning:         agtoosa refactor dead-code --apply")
        print("   • Export machine JSON:        agtoosa refactor dead-code --json")
        return 0

    if res["deleted"]:
        print(f"\n🚀 Pruned {len(res['deleted'])} dead symbol(s) across {res['files_affected']} file(s):")
        for symbol in res["deleted"]:
            print(f"   • {symbol['name']} ({symbol['path']})")
    elif not res["kept"]:
        print(f"\nℹ️  No safe symbols meeting confidence threshold '{target_confidence}' to prune. Nothing was changed.")
        return 0
    else:
        print("\nℹ️  Nothing was deleted.")
    for symbol in res["kept"]:
        print(f"   ⚠️  Needs Review: {symbol['name']} ({symbol['path']}): {symbol['reason']}")
    print("   🧪 Your tests pass." if res["tests"] == "passed" else f"   ⚠️  {NO_TESTS[0].upper()}{NO_TESTS[1:]}")
    if res["deleted"]:
        print(f"   📦 Backup ID: {res['backup_id']}")
        print(f"   🔄 To rollback, run: agtoosa refactor rollback {res['backup_id']}")
    return 0


def cmd_refactor_rollback(args: Any, workspace_root: Path) -> int:
    """Roll back an applied refactoring using backup ID."""
    refactor_engine = RefactorEngine(workspace_root)
    success = refactor_engine.rollback(args.backup_id)
    if success:
        print(f"✅ Successfully rolled back refactoring snapshot '{args.backup_id}'. Original files restored.")
        return 0
    else:
        print(f"❌ Rollback failed: Backup snapshot '{args.backup_id}' not found.")
        return 1


def cmd_refactor_backups(args: Any, workspace_root: Path) -> int:
    """List available refactoring backups."""
    refactor_engine = RefactorEngine(workspace_root)
    backups = refactor_engine.list_backups()
    if not backups:
        print("ℹ️  No refactoring backup snapshots found.")
        return 0

    print(f"📦 Available Refactoring Backups ({len(backups)}):")
    for b in backups:
        print(f"   • {b['backup_id']} ({b.get('created_at', 'unknown date')})")
        print(f"     Description: {b.get('description', '')}")
        print(f"     Files ({len(b.get('files', []))}): {', '.join(f['path'] for f in b.get('files', []))}")
    return 0
