"""Planning, project hygiene and operations."""

from agtoosa.cli.output import add_format_args


def register(add) -> None:
    deps_p = add("deps", help="Check dependency freshness and known vulnerabilities (cached, registry-aware)")
    deps_p.add_argument("action", nargs="?", choices=["check"], default="check")
    deps_p.add_argument("--offline", action="store_true", help="Use only the local cache; uncached packages are reported as unexamined")
    deps_p.add_argument("--max-major-behind", type=int, default=1, help="Warn when this many major versions behind (default 1)")
    deps_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(deps_p)

    const_p = add("constitution", help="Project constitution (docs/constitution.md) checked against every spec and plan")
    const_p.add_argument("constitution_action", choices=["init", "check", "amend"])
    const_p.add_argument("note", nargs="*", help="amend: what changed and why")
    const_p.add_argument("--story", type=str, help="check: only this story's spec")
    const_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(const_p)

    tscope_p = add("test", help="Right-sized testing: decide whether a change needs tests, and which")
    tscope_p.add_argument("test_action", choices=["scope"])
    tscope_p.add_argument("files", nargs="*", help="Changed files (default: from git)")
    tscope_p.add_argument("--ask", action="store_true", help="Tests were asked for: always required")
    tscope_p.add_argument("--skip", action="store_true", help="Explicitly skip tests for this change")
    tscope_p.add_argument("--base-ref", help="Count every file the branch changed since it left this ref, e.g. origin/main")
    tscope_p.add_argument("--run", action="store_true", help="Run the chosen tests, unless they already passed on this code")
    tscope_p.add_argument("--json", action="store_true", help="Output as JSON")

    maint_p = add("maintenance", help="Open or close a window for editing protected framework files (people only)")
    maint_p.add_argument("maintenance_action", choices=["on", "off", "status"])
    maint_p.add_argument("reason", nargs="*", help="on: why the framework files need editing")
    maint_p.add_argument("--minutes", type=int, default=60, help="on: window length (default 60, max 480)")
    maint_p.add_argument("--json", action="store_true", help="Output as JSON")

    undo_p = add("undo", help="Undo the last file-writing AgToosa command, or list what can be undone")
    undo_p.add_argument("undo_action", nargs="?", choices=["last", "list", "id"], default="last")
    undo_p.add_argument("id", nargs="?", help="With 'id': the entry to undo")
    undo_p.add_argument("--force", action="store_true", help="Undo even if the file was edited since")
    undo_p.add_argument("--json", action="store_true", help="Output as JSON")

    sbom_p = add("sbom", help="Emit a CycloneDX SBOM from manifests and lockfiles")
    sbom_p.add_argument("-o", "--output", type=str, help="Write to this file instead of stdout")
    sbom_p.add_argument("--version", type=str, help="Version of the application the SBOM describes")

    redact_p = add("redact", help="Redact secrets and PII from a file or stdin")
    redact_p.add_argument("file", nargs="?", help="File to read (default: stdin)")
    redact_p.add_argument("-o", "--output", type=str, help="Write to this file instead of stdout")
    redact_p.add_argument("--kind", action="append", choices=["email", "ssn", "card", "iban", "phone", "ip"], help="Only these PII kinds")
    redact_p.add_argument("--json", action="store_true", help="With -o: print counts as JSON")

    econ_p = add("economics", help="Cache-aware cost report and resume check for a transcript")
    econ_p.add_argument("economics_action", choices=["report", "resume-check"])
    econ_p.add_argument("file", nargs="?", help="Transcript .jsonl (default: latest in ~/.claude/projects)")
    econ_p.add_argument("--top", type=int, default=5)
    econ_p.add_argument("--max-context", type=int, default=150000)
    econ_p.add_argument("--idle-minutes", type=int, default=60)
    econ_p.add_argument("--json", action="store_true")

    queue_p = add("queue", help="File-backed run queue that survives usage limits")
    queue_p.add_argument("queue_action", choices=["add", "status", "run", "concurrency"])
    queue_p.add_argument("command_args", nargs="*", help="With add: the command to run")
    queue_p.add_argument("--name", type=str)
    queue_p.add_argument("--max-seconds", type=int, default=1800)
    queue_p.add_argument("--n", type=int, default=1, help="With concurrency: how many at once")
    queue_p.add_argument("--json", action="store_true")

    live_p = add("live-status", help="Coarse live status of the running agent (no content)")
    live_p.add_argument("live_action", nargs="?", choices=["record", "show"], default="show")
    live_p.add_argument("--line", action="store_true", help="One short line for a shell prompt; empty when no agent runs")
    live_p.add_argument("--json", action="store_true")

    maint_p = add("maintainer", help="Repository upkeep: routine planning, GitHub labels, settings, merged branches and launch readiness")
    maint_p.add_argument("maintainer_action", choices=["validate", "plan", "labels", "surface-audit", "branches", "readiness"],
                         help="validate, plan: the scheduled routine (docs/maintainer/manifest.yml); labels: compare with docs/github-labels.json; "
                              "surface-audit: compare settings with docs/github-surface-manifest.json; branches: list merged branches; "
                              "readiness: the same check as 'ship all --readiness'")
    maint_p.add_argument("--apply", action="store_true", help="labels: create and update; branches: delete. Without it nothing changes")
    maint_p.add_argument("--days", type=int, default=30, help="branches: only those merged at least this many days ago (default: 30)")
    maint_p.add_argument("--repo", type=str, help="labels, surface-audit, branches: owner/name (default: this folder's repository)")
    maint_p.add_argument("--facts", type=str, help="JSON {repo: {head_sha, open_prs}}")
    maint_p.add_argument("--findings", type=str, help="JSON {repo: [issue titles]}")
    maint_p.add_argument("--events", type=str, help="JSON of commits, PRs and CI: also reconcile the plan and print the digest (DEV-280)")
    maint_p.add_argument("--apply-plan", action="store_true", help="With --events: write the plan changes (default is a dry run)")
    maint_p.add_argument("--json", action="store_true")

    mem_p = add("agent-memory", help="Layered agent memory: soul, persona, memory")
    mem_p.add_argument("memory_action", choices=["lint", "curate", "apply", "write", "show"])
    mem_p.add_argument("role")
    mem_p.add_argument("--layer", choices=["soul", "persona", "memory"], default="memory")
    mem_p.add_argument("--text", type=str)
    mem_p.add_argument("--append", action="store_true")

    plan_p = add("plan", help="Plan: dependencies, schedule, capacity, views, estimates, what-if, import/export, report, rules, advice")
    plan_p.add_argument("plan_action", choices=["init", "sync", "check", "schedule", "capacity", "view", "set", "import", "export", "estimate", "errors", "what-if", "forecast", "report", "rules", "advise", "reconcile", "act", "check-parallel"])
    plan_p.add_argument("--all", action="store_true", help="With check-parallel: every open story")
    plan_p.add_argument("items", nargs="*", help="Story id, view name, file or key=value pairs, depending on the action")
    plan_p.add_argument("--start", type=str, help="Start date (default: today)")
    plan_p.add_argument("--end", type=str, help="End date for capacity")
    plan_p.add_argument("--since", type=str, help="Date or git ref for the report")
    plan_p.add_argument("--format", choices=["csv", "json", "yaml"], default="json")
    plan_p.add_argument("-o", "--output", type=str)
    plan_p.add_argument("--map", action="append", help="Import column mapping: column=field")
    plan_p.add_argument("--dry-run", action="store_true")
    plan_p.add_argument("--undo", action="store_true", help="With import: undo the latest import")
    plan_p.add_argument("--slip", action="append", help="what-if: DEV-123=5d")
    plan_p.add_argument("--drop", action="append", help="what-if: DEV-123")
    plan_p.add_argument("--add", action="append", help="what-if: DEV-900=3d[:DEV-100]")
    plan_p.add_argument("--accept", type=str, help="advise: accept a suggestion id")
    plan_p.add_argument("--ignore", type=str, help="advise: ignore a suggestion id")
    plan_p.add_argument("--events", type=str, help="reconcile and report --digest: JSON of commits, prs and ci (default: recent git commits)")
    plan_p.add_argument("--apply", action="store_true", help="reconcile: write the plan changes (default is a dry run)")
    plan_p.add_argument("--digest", action="store_true", help="report: blocked, stale, over-estimate and dependency-slip digest")
    plan_p.add_argument("--weekly", action="store_true", help="report --digest: weekly instead of daily")
    plan_p.add_argument("--approve", action="store_true", help="act: a person approves a gated action (needs an interactive terminal)")
    plan_p.add_argument("--breaker-open", action="store_true", help="reconcile and act: a repo circuit breaker is open, so write nothing")
    plan_p.add_argument("--seed", type=int, default=None, help="forecast: random seed (default 42)")
    plan_p.add_argument("--rounds", type=int, default=None, help="forecast: simulation rounds (capped at 5000)")
    plan_p.add_argument("--json", action="store_true")


def register_checks(add) -> None:
    structure_p = add("structure", help="Code-structure guardrails with enforcement levels (.agtoosa/structure.yml)")
    structure_p.add_argument("structure_action", choices=["init", "check"])
    structure_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(structure_p)

    compliance_p = add("compliance", help="Security validation at spec, build, review and ship with a report")
    compliance_p.add_argument("--stage", action="append", choices=["spec", "build", "review", "ship"], help="Limit to a stage (repeatable)")
    compliance_p.add_argument("--online", action="store_true", help="Allow registry lookups (default: cache only)")
    compliance_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(compliance_p)


def dispatch(args, workspace_root):
    if args.command in ("sbom", "redact"):
        from agtoosa.cli import hygiene_cmds
        return (hygiene_cmds.cmd_sbom if args.command == "sbom" else hygiene_cmds.cmd_redact)(args, workspace_root)
    elif args.command in ("test", "maintenance", "undo"):
        from agtoosa.cli import hygiene_cmds
        return {"test": hygiene_cmds.cmd_test_scope, "maintenance": hygiene_cmds.cmd_maintenance,
                "undo": hygiene_cmds.cmd_undo}[args.command](args, workspace_root)
    elif args.command in ("deps", "structure", "compliance", "constitution"):
        from agtoosa.cli import hygiene_cmds
        return getattr(hygiene_cmds, "cmd_" + args.command)(args, workspace_root)
    elif args.command in ("economics", "queue", "live-status", "maintainer", "agent-memory"):
        from agtoosa.cli import ops_cmds
        return {"economics": ops_cmds.cmd_economics, "queue": ops_cmds.cmd_queue, "live-status": ops_cmds.cmd_live_status,
                "maintainer": ops_cmds.cmd_maintainer, "agent-memory": ops_cmds.cmd_agent_memory}[args.command](args, workspace_root)
    elif args.command == "plan":
        from agtoosa.cli.plan_cmds import cmd_plan
        return cmd_plan(args, workspace_root)
    return NotImplemented
