"""``agtoosa spec new|quick|approve|amend`` (DEV-227), with linked code and scan suggestions (DEV-305)."""

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import spec_context as sx

ACTIONS = ("new", "quick", "approve", "amend", "verify", "clarify", "checklist", "analyze", "drift")


def _ask_many(question: str) -> List[str]:
    print(f"{question} (empty line to finish)")
    out: List[str] = []
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            break
        if not line:
            break
        out.append(line)
    return out


def _linked_for(workspace_root: Path, text: str) -> Tuple[List[Dict[str, Any]], str]:
    """Linked code and a note about its limits. Reading the graph never stops a spec from being written."""
    from agtoosa.graph.store import GraphStore
    from agtoosa.review.freshness import CODE_SUFFIXES, stale_reason

    db = workspace_root / ".agtoosa" / "graph.db"
    if not db.is_file():
        return [], sx.missing_note(False, None, [])
    try:
        store = GraphStore(db)
        linked = sx.linked_code(text, store.get_all_nodes(), store.get_all_edges(), CODE_SUFFIXES)
        return linked, sx.missing_note(True, stale_reason(store, workspace_root), linked)
    except (sqlite3.Error, OSError, ValueError) as exc:
        return [], sx.missing_note(True, f"The graph could not be read ({type(exc).__name__}).", [])


def _scan_suggestion(args: Any) -> Dict[str, Any]:
    from agtoosa.workflow import scan as sc

    if not args.from_scan or not args.item:
        raise sa.SpecError("--from-scan and --item go together, e.g. --from-scan <scan id> --item SCAN-001")
    try:
        report = json.loads(Path(sc.load_scan(args.from_scan)["report_json"]).read_text(encoding="utf-8"))
    except (OSError, KeyError, ValueError) as exc:
        detail = str(exc) if isinstance(exc, sc.ScanError) else f"scan {args.from_scan!r} has no readable report"
        raise sa.SpecError(detail) from exc
    return sx.from_scan_item(report, args.from_scan, args.item)


def _author(args: Any, workspace_root: Path, subject: str, interactive: bool) -> Tuple[Dict[str, Any], str]:
    """Create the spec for ``new`` and ``quick``; returns the result and the message to print."""
    title, quick = subject, args.target == "quick"
    goal, proof, criteria, tasks = args.goal, args.proof, args.criterion, args.task
    sections, extra_text, notes = [], "", []
    typed: List[Tuple[str, str]] = []
    decided: Dict[str, str] = {}
    if args.from_scan or args.item:
        if quick:
            raise sa.SpecError("--from-scan works with 'spec new', not 'spec quick'")
        found = _scan_suggestion(args)
        here = [p for p in found["paths"] if (workspace_root / p).is_file()]
        if found["paths"] and not here:
            notes.append("The cited files are not in this project. Was the scan made of another repository?")
        title, tasks = title or found["title"], tasks or [sx.scan_task(found["title"], here)]
        sections.append(found["section"])
        extra_text = " ".join([found["title"], found["reason"], *here])
    if not quick and interactive:
        title = title or input("Story title?\n> ").strip()
        if not goal:
            goal = input("What will be true when it is done?\n> ").strip()
            typed.append(("What will be true when it is done?", goal))
        if not proof:
            proof = input("How will that be shown?\n> ").strip()
            typed.append(("How will that be shown?", proof))
        decided.update(Scope=goal, Proof=proof)
        for name, question in (("Excluded", "What is out of scope?"), ("Constraints", "What must it respect?"),
                               ("Risks", "What could go wrong?")):
            decided[name] = input(f"{question} (or 'nothing')\n> ").strip()
            typed.append((question, decided[name]))
        criteria = criteria or _ask_many("Acceptance criteria")
        tasks = tasks or _ask_many("Tasks, as thin slices")
    linked: List[Dict[str, Any]] = []
    note = "Skipped (--no-links)."
    if not args.no_links:
        words = " ".join([title, goal or "", *(criteria or []), *(tasks or []), extra_text])
        linked, note = _linked_for(workspace_root, words)
        sections.append(sx.render_section(linked, note))
    result = sa.create(workspace_root, title, goal or "", proof or "", criteria, tasks, quick=quick, extra_sections=sections,
                       interview=typed, change=args.change or "", target_version=args.target_version or "",
                       decisions=decided)
    lines = [f"✅ {result['story']} written to {result['path']}"]
    lines += [t for t in ("" if args.no_links else sx.render_text(linked, note), *(f"   ⚠️  {n}" for n in notes)) if t]
    lines.append(f"   {result['version_note']}")
    lines.append(f"   Next: agtoosa spec approve {result['story']}")
    return {**result, "linked": linked, "linked_note": " ".join([*filter(None, [note]), *notes])}, "\n".join(lines)


def cmd_spec_authoring(args: Any, workspace_root: Path) -> int:
    action = args.target
    subject = " ".join(args.subject or [])
    interactive = sys.stdin.isatty() and not args.json
    try:
        if action in ("new", "quick"):
            result, message = _author(args, workspace_root, subject, interactive)
        elif action == "approve":
            result = sa.approve(workspace_root, subject, args.by or "")
            from agtoosa.workflow import plan_sync
            plan_sync.sync_safely(workspace_root, "approve")
            message = f"✅ {result['story']} approved and build-ready"
        elif action in ("clarify", "checklist", "analyze"):
            from agtoosa.workflow import spec_quality as sq
            items = getattr(sq, action)(workspace_root, subject)
            blocking = [i for i in items if i.get("severity") == "must-fix" and i.get("pass", False) is False]
            if args.json:
                print(json.dumps({"story": subject, "action": action, "items": items, "blocking": len(blocking)}, indent=2))
            else:
                for i in items:
                    mark = ("✅" if i["pass"] else "❌") if "pass" in i else "•"
                    body = i.get("item") or i.get("issue")
                    extra = i.get("ask") or i.get("fix") or ""
                    print(f"{mark} [{i['severity']}] {i.get('where', '')} {body}" + (f" -> {extra}" if extra and not i.get("pass") else ""))
                if not items:
                    print(f"✅ {action}: nothing to report for {subject}")
            return 1 if blocking else 0
        elif action == "drift":
            return _drift(args, workspace_root)
        elif action == "verify":
            from agtoosa.security import approvals
            check = approvals.verify(workspace_root, subject, "spec", sa.find_spec(workspace_root, subject))
            result = {"story": subject, **check.to_dict()}
            message = (f"✅ {subject} approval valid (by {result['approver']})" if check.valid
                       else f"🚫 {subject} approval not valid: {check.reason}")
            print(json.dumps(result, indent=2) if args.json else message)
            return 0 if check.valid else 1
        else:
            result = sa.amend(workspace_root, subject, args.note or "")
            message = f"✅ {result['story']} amended" + (" (needs re-approval)" if result["needs_reapproval"] else "")
    except (sa.SpecError, FileExistsError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    print(json.dumps(result, indent=2) if args.json else message)
    return 0


def _drift(args: Any, workspace_root: Path) -> int:
    """Print the drift summary and amendment proposals. Never edits a spec (DEV-279)."""
    from agtoosa.workflow import spec_drift

    try:
        result = spec_drift.run(workspace_root, base_ref=getattr(args, "diff", None) or "HEAD",
                                junit_path=getattr(args, "junit", None))
    except spec_drift.DriftConfigError as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 3
    proposals = spec_drift.propose_amendments(result, result["specs"])
    if args.json:
        print(json.dumps({**spec_drift.public_view(result), "proposals": proposals}, indent=2))
    else:
        print("\n".join(spec_drift.summary_lines(result)))
        for p in proposals:
            where = f"amend {p['story']}" if p["story"] else "new spec"
            print(f"\nProposal ({where}): {p['note']}")
            print("\n".join(f"  {t}" for t in p["tasks"]))
            print(f"  Run: {p['command']}")
    return 1 if result["blocked"] else 0
