"""Adapters, onboarding and release configuration."""

from agtoosa.cli.release_cmd import add_versioning_args


def register(add) -> None:
    adapters_p = add("adapters", help="Platform adapters and their earned compatibility tiers")
    ad_sub = adapters_p.add_subparsers(dest="adapters_action", required=True)
    ad_sub.add_parser("list", help="List supported platforms")
    ad_i = ad_sub.add_parser("install", help="Install the rules into platform files")
    ad_i.add_argument("platform", nargs="*")
    ad_i.add_argument("--detected", action="store_true", help="Install only the adapters of AI CLIs found on PATH")
    ad_sub.add_parser("detect", help="List AI CLIs found on PATH")
    ad_v = ad_sub.add_parser("verify", help="Run install/render/scenario checks")
    ad_v.add_argument("platform", nargs="*")
    ad_m = ad_sub.add_parser("matrix", help="Show the compatibility matrix")
    ad_m.add_argument("--write", action="store_true", help="Write docs/adapter-matrix.json and docs/adapters.md")
    ad_r = ad_sub.add_parser("record", help="Record a live scenario result with evidence")
    ad_r.add_argument("platform_id")
    ad_r.add_argument("scenario")
    ad_r.add_argument("result", choices=["pass", "fail"])
    ad_r.add_argument("--evidence", required=True)
    adapters_p.add_argument("--json", action="store_true", help="Output as JSON")

    migrate_p = add("migrate", help="Migrate legacy AgToosa layouts (reversible)")
    mg_sub = migrate_p.add_subparsers(dest="migrate_action", required=True)
    mg_l = mg_sub.add_parser("legacy", help="Plan (default) or apply a legacy migration")
    mg_l.add_argument("--apply", action="store_true")
    ids = mg_l.add_mutually_exclusive_group()
    ids.add_argument("--convert-ids", action="store_true", help="Convert custom criterion IDs to AC-n")
    ids.add_argument("--keep-legacy-ids", action="store_true", help="Keep criterion IDs (the default)")
    mg_l.add_argument("--skip-case-fix", action="store_true")
    mg_l.add_argument("--keep-legacy-hooks", action="store_true")
    mg_l.add_argument("--rewrite-refs", action="store_true", help="Also rewrite old paths in code, config and tests (undone by revert)")
    mg_l.add_argument("--include-history", action="store_true", help="Also list old paths in reports, archives and old changelog entries")
    mg_l.add_argument("--verbose", action="store_true", help="List every line instead of a count per file")
    mg_r = mg_sub.add_parser("revert", help="Undo a migration")
    mg_r.add_argument("id")
    mg_r.add_argument("--force", action="store_true", help="Restore even if migrated files were edited")
    mg_sub.add_parser("list", help="List recorded migrations")
    migrate_p.add_argument("--json", action="store_true", help="Output as JSON")

    doctor_p = add("doctor", help="Diagnose the install and project state with fixes")
    doctor_p.add_argument("--json", action="store_true", help="Output as JSON (schema in docs/doctor.md)")
    doctor_p.add_argument("--strict", action="store_true", help="Exit 1 on warnings too")
    doctor_p.add_argument("--migrate", action="store_true", help="Upgrade old state in place first")

    # agtoosa init / goal (DEV-226)
    init_p = add("init", help="Create project context files and a Master-Plan charter (never overwrites)")
    init_p.add_argument("--name", type=str, help="Project name (default: folder name)")
    init_p.add_argument("--goal", type=str, help="One-sentence project goal")
    init_p.add_argument("--users", type=str, help="Who the project is for")
    init_p.add_argument("--proof", type=str, help="How you will know it worked")
    init_p.add_argument("--workflow", type=str, help="How work is tested, reviewed and shipped")
    init_p.add_argument("--stack", type=str, help="Languages and runtime (greenfield; brownfield is detected)")
    init_p.add_argument("--epic", action="append", help="Epic title; repeat for more than one")
    init_p.add_argument("--no-input", action="store_true", help="Never prompt; unknown answers become [TODO] placeholders")
    init_p.add_argument("--json", action="store_true", help="Output as JSON")

    add_versioning_args(init_p)

    # agtoosa onboard (0.0.3): one-command setup for a new or existing repository
    onboard_p = add(
        "onboard",
        help="Set up AgToosa in a new or existing repo in one step: context, agent guardrails, hooks, MCP config and graph",
    )
    onboard_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "windsurf", "copilot"], help="Target AI agent environment (default: all)")
    onboard_p.add_argument("--name", type=str, help="Project name (default: folder name)")
    onboard_p.add_argument("--goal", type=str, help="One-sentence project goal")
    onboard_p.add_argument("--users", type=str, help="Who the project is for")
    onboard_p.add_argument("--proof", type=str, help="How you will know it worked")
    onboard_p.add_argument("--workflow", type=str, help="How work is tested, reviewed and shipped")
    onboard_p.add_argument("--stack", type=str, help="Languages and runtime (greenfield; brownfield is detected)")
    onboard_p.add_argument("--epic", action="append", help="Epic title; repeat for more than one")
    onboard_p.add_argument("--autopilot", choices=["auto", "guided", "manual", "off"],
                           help="How freely ordinary requests are acted on (first setup: auto). In a set-up project this only switches the mode")
    onboard_p.add_argument("--no-git-hooks", action="store_true", help="Do not add any git hooks")
    onboard_p.add_argument("--git-hooks", action="store_true", help="Add the git hooks that can block a commit or push without asking")
    onboard_p.add_argument("--no-mcp", action="store_true", help="Do not create or update .mcp.json")
    onboard_p.add_argument("--no-graph", action="store_true", help="Skip building the knowledge graph")
    onboard_p.add_argument("--clean", action="store_true", help="Rebuild the knowledge graph from scratch")
    onboard_p.add_argument("--dispatch-preset", type=str, default=None,
                           help="Write the safe dispatch preset for a detected AI CLI tool (for example claude-code)")
    onboard_p.add_argument("--json", action="store_true", help="Output the onboarding report as JSON")

    add_versioning_args(onboard_p)

    # agtoosa offboard (DEV-344)
    offboard_p = add("offboard", help="List everything setup added to this project, then remove it after a yes and keep a backup")
    offboard_p.add_argument("-y", "--yes", action="store_true", help="Remove without asking")
    offboard_p.add_argument("--dry-run", action="store_true", help="Only list; never ask")
    offboard_p.add_argument("--backup-dir", type=str, help="Folder outside the project for the backup (default: ~/.agtoosa/removed)")
    offboard_p.add_argument("--json", action="store_true", help="Output as JSON; removes only with --yes")

    # agtoosa release (DEV-343)
    release_p = add("release", help="Tie stories to versions: show the release plan, plan a version, or set the numbering rule")
    release_p.add_argument("release_action", nargs="?", default="show", choices=["show", "plan", "drop", "rule"],
                           help="show (default); plan <version|next> [DEV-n ...]: add a version and move stories into it; drop <version>; rule: set the numbering rule")
    release_p.add_argument("release_target", nargs="?", metavar="version", help="A version such as 0.2.0 or 1.0.0-beta.1, or 'next' for the proposed one")
    release_p.add_argument("stories", nargs="*", metavar="DEV-n", help="plan: stories to move into the version")
    release_p.add_argument("--step", choices=["patch", "minor", "major"], help="plan next: raise this number instead of the proposed one")
    release_p.add_argument("--stage", choices=["alpha", "beta", "rc"], help="plan next: plan a test release of the version")
    release_p.add_argument("--first", type=str, help="rule: the first version to work towards")
    add_versioning_args(release_p, first=False)
    release_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa merge-driver (DEV-353)
    md_p = add("merge-driver", help="Merge CHANGELOG.md, the Master-Plan and plan.json without conflicts between parallel stories")
    md_p.add_argument("md_action", choices=["install", "run"], help="install: set up .gitattributes and git config; run: called by git")
    md_p.add_argument("md_files", nargs="*", metavar="file", help="run: the base, current and other file, then the path (git's %%O %%A %%B %%P)")
    md_p.add_argument("--json", action="store_true", help="Output as JSON")

    goal_p = add("goal", help="Write a Goal Contract (outcome and success proof)")
    goal_p.add_argument("kind", choices=["project", "story"])
    goal_p.add_argument("story", nargs="?", help="Story id, required for 'goal story' (e.g. DEV-012)")
    goal_p.add_argument("--outcome", type=str, help="What will be true when done")
    goal_p.add_argument("--proof", type=str, help="The observable check that shows it")
    goal_p.add_argument("--json", action="store_true", help="Output as JSON")


def dispatch(args, workspace_root):
    if args.command == "init":
        from agtoosa.cli.intake_cmd import cmd_init
        return cmd_init(args, workspace_root)
    elif args.command == "onboard":
        from agtoosa.cli.onboard_cmd import cmd_onboard
        from agtoosa.workflow import onboard as _ob
        _ob._CLI_ACCEPT = getattr(args, "dispatch_preset", None)
        try:
            return cmd_onboard(args, workspace_root)
        finally:
            _ob._CLI_ACCEPT = None
    elif args.command == "offboard":
        from agtoosa.cli.offboard_cmd import cmd_offboard
        return cmd_offboard(args, workspace_root)
    elif args.command == "goal":
        from agtoosa.cli.intake_cmd import cmd_goal
        return cmd_goal(args, workspace_root)
    elif args.command == "adapters":
        from agtoosa.cli.platform_cmds import cmd_adapters
        return cmd_adapters(args, workspace_root)
    elif args.command == "migrate":
        from agtoosa.cli.platform_cmds import cmd_migrate
        return cmd_migrate(args, workspace_root)
    elif args.command == "doctor":
        from agtoosa.cli.platform_cmds import cmd_doctor
        return cmd_doctor(args, workspace_root)
    elif args.command == "merge-driver":
        from agtoosa.cli.release_cmd import cmd_merge_driver
        return cmd_merge_driver(args, workspace_root)
    elif args.command == "release":
        from agtoosa.cli.release_cmd import cmd_release
        return cmd_release(args, workspace_root)
    return NotImplemented
