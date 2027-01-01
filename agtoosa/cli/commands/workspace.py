"""User preferences, knowledge and workspace management."""

import argparse

from agtoosa.cli.output import add_format_args


def register(add) -> None:
    sk_p = add("skills", help="Engineering skill library and stack-matched skills")
    sk_p.add_argument("skills_action", choices=["list", "show", "install", "detect", "generate"])
    sk_p.add_argument("names", nargs="*")
    sk_p.add_argument("--dry-run", action="store_true")

    gl_p = add("global", help="User-global install of the rules, without per-repo files")
    gl_p.add_argument("global_action", choices=["install", "status", "uninstall"])
    gl_p.add_argument("platform", nargs="*")
    gl_p.add_argument("--home", type=str, help="Home directory to use (default: your home)")
    gl_p.add_argument("--detected", action="store_true", help="Only AI CLIs found on PATH")

    _p = add("install", help="Install the rules for AI assistants, per user (default) or per project")
    _p.add_argument("--platform", action="append", help="Assistant id (repeatable); default: all with a file")
    _p.add_argument("--project", action="store_true", help="Write project-scoped files in this repository")
    _p.add_argument("--home", type=str, help="Home directory to use (default: your home)")
    # DEV-407: the project by default; anything wider only with a flag.
    un_p = add("uninstall", help="Remove AgToosa from this project (default); --global, --tool or --all for more",
               description="Removes AgToosa's setup from the current project only, the same as agtoosa offboard. "
                           "--global also removes the managed blocks in your home folder, --tool also uninstalls "
                           "the tool itself as the last step, and --all does both. Lists everything and asks first.")
    un_p.add_argument("--global", dest="global_", action="store_true", help="Also remove the managed blocks in your home folder")
    un_p.add_argument("--tool", action="store_true", help="Also uninstall the tool itself, last (brew, uv tool or pipx)")
    un_p.add_argument("--all", action="store_true", help="Same as --global --tool")
    un_p.add_argument("-y", "--yes", action="store_true", help="Remove without asking")
    un_p.add_argument("--dry-run", action="store_true", help="Only list; never ask")
    un_p.add_argument("--json", action="store_true", help="Output as JSON; removes only with --yes")
    un_p.add_argument("--backup-dir", type=str, help="Folder outside the project for the backup (default: ~/.agtoosa/removed)")
    un_p.add_argument("--home", type=str, help="Home directory for --global (implies --global)")
    un_p.add_argument("--project", action="store_true", help=argparse.SUPPRESS)
    un_p.add_argument("--platform", action="append", help=argparse.SUPPRESS)

    st_p = add("state", help="Where AgToosa keeps its state: in the repo or outside it")
    st_p.add_argument("state_action", choices=["status", "externalize", "internalize"])
    st_p.add_argument("folder", nargs="?", help="With externalize: a folder outside the repository")

    evd_p = add("logs", help="Ingest logs and CI failures into redacted templates and search them")
    evd_p.add_argument("evidence_action", choices=["ingest", "search"], help="ingest log|ci FILE | search WORDS")
    evd_p.add_argument("items", nargs="*")

    frs_p = add("freshness", help="Track which recorded evidence went stale because its inputs changed")
    frs_p.add_argument("evidence_action", choices=["record", "stale", "forget"], help="record KEY RESULT INPUT... | stale | forget KEY")
    frs_p.add_argument("items", nargs="*")

    dec_p = add("decide", help="The one decision that unblocks the next step")
    dec_p.add_argument("--story", type=str)
    dec_p.add_argument("--json", action="store_true")

    lvl_p = add("level", help="Experience level: how much explanation replies carry")
    lvl_p.add_argument("level_action", choices=["show", "set"])
    lvl_p.add_argument("value", nargs="?", help="beginner, standard, expert or auto")

    ovr_p = add("override", help="Propose and (as a person) approve logged overrides of findings")
    ovr_p.add_argument("override_action", choices=["propose", "approve", "revoke", "list"])
    ovr_p.add_argument("items", nargs="*")
    ovr_p.add_argument("--days", type=int, default=30)

    scf_p = add("scaffold", help="Architecture-first scaffolding and pattern validation")
    scf_p.add_argument("scaffold_action", choices=["patterns", "init", "validate"])
    scf_p.add_argument("items", nargs="*")
    scf_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(scf_p)

    cpt_p = add("checkpoint", help="Human verification checkpoints at the end of a build phase")
    cpt_p.add_argument("checkpoint_action", choices=["status", "confirm"])
    cpt_p.add_argument("story")
    cpt_p.add_argument("phase", nargs="?")
    cpt_p.add_argument("--verifier", type=str)

    hel_p = add("hello", help="Calm start: say hi, pick a project, see the next step")
    hel_p.add_argument("--pick", type=str, help="Project name or number")
    hel_p.add_argument("--home", type=str)

    bud_p = add("budget", help="Lean token budget: light first start and lean context per slice")
    bud_p.add_argument("budget_action", choices=["first-start", "slice"])
    bud_p.add_argument("story", nargs="?")
    bud_p.add_argument("--json", action="store_true")

    rol_p = add("roles", help="Role agents and per-job model routing")
    rol_p.add_argument("roles_action", choices=["list", "route", "specialists"],
                       help="list: roles and tiers; route: the role for a job; specialists: job and review lanes with the commands each uses")
    rol_p.add_argument("job", nargs="?")
    rol_p.add_argument("--json", action="store_true")

    trk_p = add("track", help="Dogfood track in the Agtoosa repo: engine (internal logic) or product (next specs)")
    trk_p.add_argument("track_value", nargs="?", choices=["engine", "product", "auto"])
    trk_p.add_argument("--request", nargs="+", help="Show the track for one request; words like 'engine' or 'internal logic' select engine")
    trk_p.add_argument("--json", action="store_true")

    cnt_p = add("content", help="Read a document (md, docx, xlsx, pptx) into cited sections")
    cnt_p.add_argument("file", nargs="?")
    cnt_p.add_argument("--adapters", action="store_true", help="Show which optional adapters (pdf, ocr, audio) are installed")
    cnt_p.add_argument("--json", action="store_true")
    cnt_p.add_argument("--limit", type=int, default=20)

    inq_p = add("investigate", help="Cited answer from the graph, with uncertainty and missing evidence")
    inq_p.add_argument("question", nargs="+")
    inq_p.add_argument("--json", action="store_true")

    led_p = add("ledger", help="Capability and evidence ledger (measured vs claimed)")
    led_p.add_argument("--json", action="store_true")

    wsp_p = add("workspace", help="Adopt projects and propagate updates across them")
    wsp_p.add_argument("workspace_action", choices=["adopt", "list", "status", "propagate"])
    wsp_p.add_argument("target", nargs="?", help="With adopt: the project folder (default .)")
    wsp_p.add_argument("--name", type=str)
    wsp_p.add_argument("--apply", action="store_true")
    wsp_p.add_argument("--home", type=str)


def dispatch(args, workspace_root):
    if args.command in ("skills", "global", "state", "install", "uninstall"):
        from agtoosa.cli import setup_cmds
        return {"skills": setup_cmds.cmd_skills, "global": setup_cmds.cmd_global, "state": setup_cmds.cmd_state,
                "install": setup_cmds.cmd_install, "uninstall": setup_cmds.cmd_uninstall}[args.command](args, workspace_root)
    elif args.command in ("logs", "freshness", "decide", "level", "override", "scaffold"):
        from agtoosa.cli import insight_cmds
        return {"logs": insight_cmds.cmd_evidence, "freshness": insight_cmds.cmd_evidence, "decide": insight_cmds.cmd_decide,
                "level": insight_cmds.cmd_level, "override": insight_cmds.cmd_override,
                "scaffold": insight_cmds.cmd_scaffold}[args.command](args, workspace_root)
    elif args.command == "track":
        from agtoosa.cli import flow_cmds
        return flow_cmds.cmd_track(args, workspace_root)
    elif args.command in ("checkpoint", "hello", "budget", "roles", "workspace"):
        from agtoosa.cli import flow_cmds
        return {"checkpoint": flow_cmds.cmd_checkpoint, "hello": flow_cmds.cmd_hello, "budget": flow_cmds.cmd_budget,
                "roles": flow_cmds.cmd_roles, "workspace": flow_cmds.cmd_workspace}[args.command](args, workspace_root)
    elif args.command in ("content", "investigate", "ledger"):
        from agtoosa.cli import knowledge_cmds
        return {"content": knowledge_cmds.cmd_content, "investigate": knowledge_cmds.cmd_investigate,
                "ledger": knowledge_cmds.cmd_ledger}[args.command](args, workspace_root)
    return NotImplemented
