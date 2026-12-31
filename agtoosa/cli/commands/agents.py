"""Skills, agent setup and hooks."""


def register(add) -> None:
    # agtoosa skill ... (DEV-037)
    skill_p = add("skill", help="Universal multi-host agent skill installation")
    skill_sub = skill_p.add_subparsers(dest="skill_action", required=True)
    skill_inst_p = skill_sub.add_parser("install", help="Install skill files for any supported agent host")
    skill_inst_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "gemini", "antigravity"], help="Target location (default: all; agents = portable .agents/skills, opencode = .opencode/skills; host names are compatibility aliases)")
    skill_inst_p.add_argument("-p", "--path", type=str, help="Custom output directory or file path")
    skill_inst_p.add_argument("--workflows", action="store_true", help="Install the everyday slash commands (/ag, /ag-plan, /ag-build, /ag-ship, /ag-status) instead of the single bundle")
    skill_inst_p.add_argument("--advanced", action="store_true", help="Also add the opt-in commands; implies --workflows")
    skill_inst_p.add_argument("--json", action="store_true", help="Output installation summary as JSON")
    skill_rm_p = skill_sub.add_parser("remove", help="Remove the opt-in slash commands from this project")
    skill_rm_p.add_argument("--advanced", action="store_true", required=True, help="Remove every opt-in command Agtoosa installed; your own files stay")
    skill_rm_p.add_argument("--json", action="store_true", help="Output as JSON")
    skill_list_p = skill_sub.add_parser("list", help="List workflow skills and their up-front context cost")
    skill_list_p.add_argument("--json", action="store_true", help="Output as JSON")
    skill_route_p = skill_sub.add_parser("route", help="Pick the skill for a request deterministically (explains every candidate)")
    skill_route_p.add_argument("request", nargs="+", help="The request text")
    skill_route_p.add_argument("--json", action="store_true", help="Output as JSON")
    skill_check_p = skill_sub.add_parser("check", help="Validate the skill catalog: priorities, fallbacks, deprecations")
    skill_check_p.add_argument("--json", action="store_true", help="Output as JSON")


    # agtoosa agent-init ... (DEV-058)
    agent_init_p = add("agent-init", help="Enforce AgToosa architectural guardrails in AGENTS.md and CLAUDE.md")
    agent_init_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "windsurf", "copilot"], help="Target AI agent environment (default: all)")
    agent_init_p.add_argument("--no-git-hooks", action="store_true", help="Do not add any git hooks")
    agent_init_p.add_argument("--git-hooks", action="store_true", help="Add the git hooks that can block a commit or push without asking")
    agent_init_p.add_argument("--json", action="store_true", help="Output status report as JSON")


def register_hooks(add) -> None:
    # agtoosa hook ... (DEV-200)
    hook_p = add("hook", help="Agent-host hook guard: block unsafe tool calls before they run")
    hook_sub = hook_p.add_subparsers(dest="hook_action")
    hook_sub.add_parser("pre-tool-use", help="Hook entrypoint: read a PreToolUse event on stdin, exit 2 to block")
    hook_sub.add_parser("install", help="Install the Claude Code PreToolUse hook into .claude/settings.json")
    hook_sub.add_parser("uninstall", help="Remove only the AgToosa hook entries")
    hook_status_p = hook_sub.add_parser("status", help="Report whether the hook is installed")
    hook_status_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa autopilot (alias for agent-init)
    autopilot_p = add("autopilot", help="Turn on zero-friction architecture autopilot for AI agents and git hooks (alias for 'agent-init')")
    autopilot_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "windsurf", "copilot"], help="Target AI agent environment (default: all)")
    autopilot_p.add_argument("--no-git-hooks", action="store_true", help="Do not add any git hooks")
    autopilot_p.add_argument("--git-hooks", action="store_true", help="Add the git hooks that can block a commit or push without asking")
    autopilot_p.add_argument("--json", action="store_true", help="Output status report as JSON")

    # agtoosa setup (alias for agent-init)
    setup_p = add("setup", help="Set up AI agent guardrails and automated git hooks (alias for 'agent-init')")
    setup_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "windsurf", "copilot"], help="Target AI agent environment (default: all)")
    setup_p.add_argument("--no-git-hooks", action="store_true", help="Do not add any git hooks")
    setup_p.add_argument("--git-hooks", action="store_true", help="Add the git hooks that can block a commit or push without asking")
    setup_p.add_argument("--json", action="store_true", help="Output status report as JSON")
    setup_p.add_argument("--only", choices=["rules", "skills", "guard", "hooks"],
                         help="Reinstall one part: agent rules, skills and slash commands, the Claude Code guard, or git hooks")
    setup_p.add_argument("--clean", action="store_true", help="With --only: also remove what an older version left in that part")
    setup_sub = setup_p.add_subparsers(dest="setup_action")
    setup_tx = setup_sub.add_parser("transaction", help="List setup runs, or put back the files from before one")
    setup_tx_sub = setup_tx.add_subparsers(dest="transaction_action", required=True)
    setup_status = setup_tx_sub.add_parser("status", help="List recorded setup runs, newest first")
    setup_recover = setup_tx_sub.add_parser("recover", help="Restore the files as they were before a setup run")
    setup_recover.add_argument("transaction_id")
    setup_recover.add_argument("--force", action="store_true", help="Restore even files edited since; those edits are lost")
    for sub_p in (setup_status, setup_recover):
        sub_p.add_argument("--json", action="store_true", help="Output as JSON")


def dispatch(args, workspace_root):
    if args.command == "skill":
        if args.skill_action == "install":
            from agtoosa.cli.graph_cmd import cmd_skill_install
            return cmd_skill_install(args, workspace_root)
        if args.skill_action == "remove":
            from agtoosa.cli.graph_cmd import cmd_skill_remove
            return cmd_skill_remove(args, workspace_root)
        if args.skill_action in ("route", "check"):
            from agtoosa.cli.hygiene_cmds import cmd_skill_route
            return cmd_skill_route(args, workspace_root)
        if args.skill_action == "list":
            from agtoosa.cli.graph_cmd import cmd_skill_list
            return cmd_skill_list(args, workspace_root)
    elif args.command in ("agent-init", "autopilot", "setup"):
        from agtoosa.cli.lifecycle_cmd import cmd_agent_init
        return cmd_agent_init(args, workspace_root)
    elif args.command == "hook":
        from agtoosa.cli.hook_cmd import cmd_hook
        return cmd_hook(args, workspace_root)
    return NotImplemented
