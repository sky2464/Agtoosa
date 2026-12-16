"""``deps``, ``structure`` and ``compliance`` commands (DEV-206, DEV-207, DEV-208)."""

from pathlib import Path
from typing import Any

from agtoosa.cli import output as out
from agtoosa.core.findings import RunResult, Unexamined
from agtoosa.workflow import compliance as cp
from agtoosa.workflow import deps as dp
from agtoosa.workflow import structure_rules as sr

DEPS_RULES = {"AGT-DEPS-VULN": "Dependency has a known advisory", "AGT-DEPS-STALE": "Dependency is behind the latest major version",
              "AGT-DEPS-UNPINNED": "Dependency is not pinned, so advisories cannot be matched",
              "AGT-DEPS-MANIFEST": "A dependency manifest could not be parsed"}


def cmd_deps(args: Any, root: Path) -> int:
    res = dp.check(root, offline=args.offline, max_major_behind=args.max_major_behind)
    result = RunResult("deps", findings=res["findings"], rules=dict(DEPS_RULES), strict=args.strict)
    result.receipt.requested = res["dependencies"]
    result.receipt.analyzed = res["checked"]
    result.receipt.unexamined += [Unexamined(f"{u['item']}: {u['reason']}", "not_indexed", True) for u in res["unexamined"]]
    if args.out_format == "text":
        args.out_format = "markdown"
    return out.emit(args, result)


def cmd_structure(args: Any, root: Path) -> int:
    if args.structure_action == "init":
        path = root / sr.CONFIG
        if path.exists():
            return out.tool_error(args, "structure", f"{sr.CONFIG} already exists; not overwriting")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(sr.DEFAULT_TEXT, encoding="utf-8")
        print(f"✅ Wrote {sr.CONFIG}")
        return 0
    try:
        res = sr.run(root)
    except sr.StructureError as exc:
        return out.tool_error(args, "structure", str(exc))
    result = RunResult("structure", findings=res["findings"], rules=dict(sr.RULE_IDS), strict=args.strict)
    result.receipt.requested = res["examined"] + len(res["unexamined"])
    result.receipt.analyzed = res["examined"]
    result.receipt.unexamined += [Unexamined(u, "parse_failure", True) for u in res["unexamined"]]
    if not res["configured"]:
        return out.tool_error(args, "structure", f"no rules configured; run 'agtoosa structure init' to create {sr.CONFIG}")
    if args.out_format == "text":
        args.out_format = "markdown"
    return out.emit(args, result)


def cmd_compliance(args: Any, root: Path) -> int:
    report = cp.run_stages(root, args.stage or None, offline=not args.online, strict=args.strict)
    result = report["result"]
    if args.out_format == "text":
        text = cp.markdown(report)
        if getattr(args, "out_file", None):
            Path(args.out_file).write_text(text, encoding="utf-8")
        else:
            print(text)
        return result.exit_code
    return out.emit(args, result)
