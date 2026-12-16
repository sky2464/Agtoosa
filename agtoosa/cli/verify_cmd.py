"""``agtoosa verify [gate...]`` (DEV-232): the numbered gate suite."""

from pathlib import Path
from typing import Any

from agtoosa.cli import output as out
from agtoosa.cli.graph_cmd import get_default_db_path
from agtoosa.core import findings as fd
from agtoosa.security import policy as pol
from agtoosa.workflow import verify as vf


def cmd_verify(args: Any, workspace_root: Path) -> int:
    requested = [vf.BY_NUMBER.get(g, g) for g in (args.gates or [])]
    unknown = [g for g in requested if g not in vf.GATES]
    if unknown:
        return out.tool_error(args, "verify", f"unknown gate(s): {', '.join(unknown)}; expected one of "
                                              + ", ".join(f"{n}={g}" for g, n in vf.GATES.items()))
    store = None
    db_path = get_default_db_path(workspace_root)
    if db_path.exists():
        from agtoosa.graph.store import GraphStore
        store = GraphStore(db_path)
    try:
        result = vf.run_gates(workspace_root, requested or None, store, strict=args.strict)
    except (pol.PolicyError, OSError) as exc:
        return out.tool_error(args, "verify", f"could not run gates: {exc}")
    if args.out_format == "text":
        args.out_format = "markdown"
    return out.emit(args, result)
