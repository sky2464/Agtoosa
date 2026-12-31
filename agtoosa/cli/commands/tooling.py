"""Developer tools and integrity checks."""

import argparse

from agtoosa.cli.output import add_format_args


def register(add) -> None:
    ka_p = add("keep-awake", help="Run a command with the system kept awake (optional, no-op if unsupported)")
    ka_p.add_argument("run_args", nargs=argparse.REMAINDER, help="-- command ...")

    sb_p = add("sandbox", help="Run a command with a throwaway home directory and no credentials")
    sb_p.add_argument("run_args", nargs=argparse.REMAINDER, help="-- command ...")

    stack_p = add("stack", help="Stack-aware package checks and workspace notes placement")
    stack_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(stack_p)

    am_p = add("arch-map", help="Check docs/architecture-map.md against the code")
    am_p.add_argument("map_action", choices=["init", "check"])
    am_p.add_argument("--update", action="store_true", help="With init: refresh an existing map, keeping descriptions")
    am_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(am_p)

    tc_p = add("typecheck", help="Optional external type-safety hook (off by default)")
    tc_p.add_argument("files", nargs="*")

    addon_p = add("addons", help="Which add-ons would load for a command")
    addon_p.add_argument("command_name")

    add("parity", help="Check that every installed AI-tool adapter carries the same rules")

    integ_p = add("integrity", help="Plan integrity: detect stories dropped since a git ref")
    integ_p.add_argument("--since", default="HEAD~1", help="Git ref to compare with (default HEAD~1)")


def dispatch(args, workspace_root):
    from agtoosa.cli import tooling_cmds
    return {"keep-awake": tooling_cmds.cmd_keep_awake, "sandbox": tooling_cmds.cmd_sandbox, "stack": tooling_cmds.cmd_stack,
            "arch-map": tooling_cmds.cmd_arch_map, "typecheck": tooling_cmds.cmd_typecheck, "addons": tooling_cmds.cmd_addons,
            "parity": tooling_cmds.cmd_parity, "integrity": tooling_cmds.cmd_integrity}[args.command](args, workspace_root)
