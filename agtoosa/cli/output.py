"""Shared ``--format`` handling for commands that follow the exit-code contract (DEV-244, DEV-245)."""

from pathlib import Path
from typing import Any, Callable, Optional

from agtoosa.core import findings as fd

FORMATS = ("text", "json", "sarif", "markdown")


def add_format_args(parser: Any) -> None:
    parser.add_argument("--format", dest="out_format", choices=FORMATS, default="text",
                        help="Output format. json, sarif and markdown follow the exit-code contract (see docs/exit-codes.md)")
    parser.add_argument("-o", "--output", dest="out_file", type=str, help="Write the formatted report to a file instead of stdout")
    parser.add_argument("--strict-coverage", action="store_true",
                        help="Treat unsupported-language and oversized files as required: not examining them makes the run incomplete")


def wants_machine_output(args: Any) -> bool:
    return getattr(args, "out_format", "text") in ("json", "sarif", "markdown")


def tool_error(args: Any, tool: str, message: str) -> int:
    if getattr(args, "out_format", "text") == "text":
        args.out_format = "markdown"
    return emit(args, fd.RunResult(tool, error=message))


def emit(args: Any, result: fd.RunResult) -> int:
    """Print or write the report in the requested format and return the contract exit code."""
    text = fd.render(result, args.out_format)
    if getattr(args, "out_file", None):
        Path(args.out_file).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return result.exit_code


def run_with_receipt(args: Any, workspace_root: Path, store: Any, result: fd.RunResult,
                     scope: Optional[list] = None) -> int:
    from agtoosa.workflow.receipts import build_receipt
    result.receipt = build_receipt(store, workspace_root, scope, require_all=getattr(args, "strict_coverage", False))
    return emit(args, result)
