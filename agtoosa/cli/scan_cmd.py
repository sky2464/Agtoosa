"""``agtoosa scan``: scan a repository you do not own into a graph and report (DEV-283)."""

import json
import sys
from pathlib import Path
from typing import Any

from agtoosa.parser.scanner import ScanLimits
from agtoosa.workflow import scan as sc
from agtoosa.workflow import scan_diff as sd
from agtoosa.workflow import scan_export as sx
from agtoosa.workflow import scan_fleet as sf


def _limits(args: Any) -> ScanLimits:
    base = ScanLimits.from_env()
    return ScanLimits(
        max_file_bytes=base.max_file_bytes,
        max_total_bytes=int(args.max_mb * 1024 * 1024) if getattr(args, "max_mb", None) else base.max_total_bytes,
        max_files=args.max_files or base.max_files,
        max_seconds=args.max_seconds or base.max_seconds,
        max_depth=base.max_depth,
    )


def _print_summary(result: dict) -> None:
    report, meta = result["report"], result["meta"]
    s, lang = report["summary"], report["languages"]
    print(f"\n🔎 Scanned {meta['target']}" + (f" @ {meta['ref']}" if meta.get("ref") else ""))
    print("═" * 70)
    print(f"   {s['files_scanned']} files, {s['nodes']} nodes, {s['edges']} edges; {lang['coverage_pct']}% of files have a parser")
    if s.get("truncated"):
        print(f"   ⚠️  stopped early at the {s['truncated']} limit; the report covers only what was read")
    langs = ", ".join(f"{r['name']} ({r['files']})" for r in lang["families"][:6]) or "none"
    print(f"   Languages:  {langs}")
    if report["frameworks"]:
        print("   Frameworks: " + ", ".join(f["name"] for f in report["frameworks"]))
    print(f"   Cycles: {len(report['cycles'])}   Untested source files: {report['tests']['untested_source_files']}   "
          f"Dead-code candidates: {report['dead_code']['candidates']}   Risky files: {len(report['risky_files'])}")
    for item in report["backlog"][:5]:
        print(f"   • {item['id']} [{item['priority']}] {item['title']}")
    print("─" * 70)
    print(f"   Report:   {meta['report_md']}")
    print(f"   Graph:    {meta['graph_db']}")
    print(f"   Studio:   agtoosa scan {meta['target']} --serve   (read-only)")
    print(f"   MCP:      agtoosa mcp --scan {meta['id']}")
    print("═" * 70 + "\n")


def cmd_scan(args: Any, workspace_root: Path) -> int:
    if getattr(args, "list", False):
        rows = sc.list_scans()
        if getattr(args, "json", False):
            print(json.dumps(rows, indent=2))
        else:
            for row in rows:
                print(f"{row['id']}  {row['scanned_at']}  {row['target']}")
            if not rows:
                print("No scans yet. Run: agtoosa scan <path or https git url>")
        return 0
    if getattr(args, "target", None) in ("fleet", "rescan", "report") and not Path(args.target).is_dir():
        return _subcommand(args)
    if not getattr(args, "target", None):
        print("❌ Give a path or an https git URL: agtoosa scan <path or url>", file=sys.stderr)
        return 2
    if args.adopt and not Path(args.target).expanduser().is_dir():
        print("❌ --adopt sets up a local repository you own; give a local path.", file=sys.stderr)
        return 2
    baseline = None
    if getattr(args, "baseline", None):
        try:
            baseline = _load_report(args.baseline)  # read before the scan, which may overwrite the same scan directory
        except sc.ScanError as exc:
            print(f"❌ {exc}", file=sys.stderr)
            return 1
    try:
        result = sc.run_scan(
            args.target, ref=args.ref, out_dir=Path(args.out) if args.out else None, limits=_limits(args),
            allowed_hosts=args.allow_host or None,
        )
    except sc.ScanError as exc:
        print(f"❌ Scan failed: {exc}", file=sys.stderr)
        return 1

    adopted = None
    if args.adopt:
        from agtoosa.workflow import onboard as ob
        adopted = ob.onboard(Path(result["meta"]["root"]))

    diff = sd.diff_reports(baseline, result["report"]) if baseline is not None else None
    if args.json:
        payload = {"meta": result["meta"], "report": result["report"]}
        if diff is not None:
            payload["baseline_diff"] = diff
        if adopted is not None:
            payload["adopt"] = adopted
        print(json.dumps(payload, indent=2))
    else:
        _print_summary(result)
        if diff is not None:
            print(sd.render_markdown(diff))
        if adopted is not None:
            print(f"✅ Adopted: onboarded {result['meta']['root']} (graph: {adopted['graph'].get('db')}).")
    if args.serve:
        return _serve(args, result["meta"])
    return 0


def _serve(args: Any, meta: dict) -> int:
    from agtoosa.graph.server import run_studio_server
    from agtoosa.graph.store import GraphStore

    store = GraphStore(Path(meta["graph_db"]))
    try:
        server = run_studio_server(store, Path(meta["root"]), port=args.port or 8080, host="127.0.0.1", read_only=True)
    except OSError as exc:
        print(f"❌ Could not start Studio: {exc}", file=sys.stderr)
        return 1
    server.page_cache.warm_page()
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"🚀 Studio (read-only) over the scan at {url}\n   Press Ctrl+C to stop.", flush=True)
    if args.open:
        import webbrowser
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 Studio stopped.")
        server.server_close()
    return 0


def _load_report(ref: str) -> dict:
    meta = sc.load_scan(ref)
    try:
        return json.loads(Path(meta["report_json"]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise sc.ScanError(f"scan {ref!r} has no readable report ({exc})") from exc


def _subcommand(args: Any) -> int:
    if not args.extra:
        print(f"❌ agtoosa scan {args.target} needs " + ("a scan id" if args.target == "report" else "a manifest file"), file=sys.stderr)
        return 2
    try:
        if args.target == "report":
            return _cmd_report(args)
        out = Path(args.out) if args.out else None
        if args.target == "fleet":
            summary = sf.run_fleet(Path(args.extra), out_dir=out)
            if args.json:
                print(json.dumps(summary, indent=2))
            else:
                print((Path(summary["dir"]) / sf.FLEET_MD).read_text(encoding="utf-8"))
                print(f"Graph: {summary['graph_db']}")
            return 0 if summary["totals"]["ok"] else 1
        facts = json.loads(Path(args.facts).read_text(encoding="utf-8")) if args.facts else {}
        result = sf.run_rescan(Path(args.extra), out_dir=out, facts=facts)
    except (sc.ScanError, OSError, ValueError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({k: v for k, v in result.items() if k != "digest"}, indent=2, default=str))
    else:
        print(result["digest"])
    return 0


def _cmd_report(args: Any) -> int:
    meta = sc.load_scan(args.extra)
    report = _load_report(args.extra)
    diff = sd.diff_reports(_load_report(args.baseline), report) if args.baseline else None
    text = sx.export_report(report, args.format, diff)
    dest = Path(args.out).expanduser().resolve() if args.out else Path(meta["report_md"]).with_name(f"share.{args.format}")
    root = Path(meta["root"]).resolve()
    if dest == root or root in dest.parents:
        raise sc.ScanError(f"{dest} is inside the scanned repository; a scan never writes into the repository it reads")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    print(f"✅ Shareable report: {dest}")
    return 0
