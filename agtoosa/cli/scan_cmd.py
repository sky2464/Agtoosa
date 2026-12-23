"""``agtoosa scan``: scan a repository you do not own into a graph and report (DEV-283)."""

import json
import sys
from pathlib import Path
from typing import Any

from agtoosa.parser.scanner import ScanLimits
from agtoosa.workflow import scan as sc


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
    if not getattr(args, "target", None):
        print("❌ Give a path or an https git URL: agtoosa scan <path or url>", file=sys.stderr)
        return 2
    if args.adopt and not Path(args.target).expanduser().is_dir():
        print("❌ --adopt sets up a local repository you own; give a local path.", file=sys.stderr)
        return 2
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

    if args.json:
        payload = {"meta": result["meta"], "report": result["report"]}
        if adopted is not None:
            payload["adopt"] = adopted
        print(json.dumps(payload, indent=2))
    else:
        _print_summary(result)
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
