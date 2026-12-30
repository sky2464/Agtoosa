"""keep-awake, sandbox, stack, arch-map, typecheck, addons, parity and integrity commands."""

import subprocess
import sys
from pathlib import Path
from typing import Any

from agtoosa.cli import output as out
from agtoosa.core.findings import RunResult
from agtoosa.workflow import devtools as dt

RULES = {"AGT-STACK-MULTILOCK": "Lockfiles from different package managers", "AGT-STACK-MANAGER": "packageManager disagrees with the lockfile",
         "AGT-STACK-NOLOCK": "Dependencies without a lockfile", "AGT-STACK-MANIFEST": "Manifest cannot be parsed",
         "AGT-NOTES-PLACEMENT": "Workspace note outside docs/notes", "AGT-MAP-MISSING": "No architecture map",
         "AGT-MAP-UNMAPPED": "Module missing from the architecture map", "AGT-MAP-STALE": "Map entry for a module that no longer exists"}


def _fail(msg: str) -> int:
    print(f"❌ {msg}", file=sys.stderr)
    return 3


def _strip(argv: list) -> list:
    return argv[1:] if argv[:1] == ["--"] else argv


def cmd_keep_awake(args: Any, root: Path) -> int:
    try:
        argv, tool = dt.keep_awake_argv(_strip(args.run_args))
    except dt.ToolError as exc:
        return _fail(str(exc))
    if tool is None:
        print("ℹ️  No sleep inhibitor on this system; running the command as is.", file=sys.stderr)
    return subprocess.call(argv)


def cmd_sandbox(args: Any, root: Path) -> int:
    try:
        res = dt.run_isolated(_strip(args.run_args), cwd=root)
    except (dt.ToolError, OSError) as exc:
        return _fail(str(exc))
    sys.stdout.write(res["stdout"])
    sys.stderr.write(res["stderr"])
    return res["exit_code"]


def _emit(args: Any, name: str, findings: list) -> int:
    result = RunResult(name, findings=findings, rules=dict(RULES), strict=args.strict)
    result.receipt.requested = result.receipt.analyzed = 1
    if args.out_format == "text":
        args.out_format = "markdown"
    return out.emit(args, result)


def cmd_stack(args: Any, root: Path) -> int:
    return _emit(args, "stack", dt.stack_findings(root))


def cmd_arch_map(args: Any, root: Path) -> int:
    if args.map_action == "init":
        path = root / dt.MAP_FILE
        if path.exists() and not args.update:
            return _fail(f"{dt.MAP_FILE} exists; pass --update to refresh it")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dt.map_text(root), encoding="utf-8")
        print(f"✅ Wrote {dt.MAP_FILE}")
        return 0
    return _emit(args, "arch-map", dt.map_findings(root))


def cmd_typecheck(args: Any, root: Path) -> int:
    try:
        res = dt.typecheck(root, args.files or [])
    except (dt.ToolError, subprocess.TimeoutExpired, OSError) as exc:
        return _fail(str(exc))
    print({"off": "ℹ️  ", "missing": "⚠️  ", "pass": "✅ ", "fail": "❌ "}[res["status"]] + res["status"] + (": " + res["detail"] if res["detail"] else ""))
    return 1 if res["status"] == "fail" else 0


def cmd_addons(args: Any, root: Path) -> int:
    try:
        res = dt.addons_to_load(root, args.command_name)
    except dt.ToolError as exc:
        return _fail(str(exc))
    print(f"Load for '{args.command_name}': {', '.join(res['load']) or 'nothing'}")
    print(f"Stay unloaded: {', '.join(res['skipped']) or 'nothing'}")
    return 0


def cmd_parity(args: Any, root: Path) -> int:
    res = dt.parity(root)
    for f, v in sorted(res["files"].items()):
        print(f"{'✅' if v['state'] == 'same' else '⚠️ '} {f}: {v['state']}")
    if not res["files"]:
        print("No adapter files installed.")
    if res["needs_update"]:
        print("Run `agtoosa adapters install` to bring them in line.")
    return 0 if res["consistent"] else 1


def cmd_integrity(args: Any, root: Path) -> int:
    try:
        gone = dt.dropped_stories(root, args.since)
    except dt.ToolError as exc:
        return _fail(str(exc))
    for sid in gone:
        print(f"❌ {sid} was in the Master-Plan at {args.since} and is gone without a Done spec")
    print("✅ Nothing dropped" if not gone else f"{len(gone)} dropped")
    return 1 if gone else 0


def cmd_benchmark_retrieval(args: Any, root: Path) -> int:
    """`agtoosa benchmark retrieval --dataset {locomo,longmemeval} --k N` (DEV-324)."""
    import json as _json
    from agtoosa.benchmark import retrieval_bench as rb

    cache = Path(args.cache) if getattr(args, "cache", None) else Path.home() / ".cache" / "agtoosa" / "datasets"
    judgments = None
    if getattr(args, "judgments", None):
        judgments = _json.loads(Path(args.judgments).read_text(encoding="utf-8"))
    try:
        report = rb.run(args.dataset, args.k, cache, n=args.n, seed=args.seed, judgments=judgments,
                        path=Path(args.path) if getattr(args, "path", None) else None)
    except (rb.BenchmarkError, OSError, ValueError, KeyError) as exc:
        print(f"❌ {exc}")
        return 1
    out = rb.write_report(report, root / (args.output or "docs/evidence/retrieval-bench"))
    if getattr(args, "json", False):
        print(_json.dumps({k: v for k, v in report.items() if k != "per_question"}, indent=2))
    else:
        print(f"📏 {report['dataset']} recall@{report['k']} = {report['recall_at_k']} "
              f"(n={report['n']}, seed={report['seed']}, sha256 {report['dataset_sha256'][:12]}…)")
        if "qa" in report:
            qa = report["qa"]
            print(f"   QA accuracy {qa['accuracy']}, judge agreement {qa['judge_agreement']}, kappa {qa['kappa']}")
        print(f"   Report: {out}")
    if "qa" in report and not report["qa"]["passed"]:
        print(f"❌ Judge agreement too low: kappa {report['qa']['kappa']} < {rb.KAPPA_FLOOR}; scores rejected")
        return 1
    return 0
