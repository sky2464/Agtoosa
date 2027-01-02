"""Policy, verification and the story lifecycle."""

from agtoosa.cli.output import add_format_args
from agtoosa.core.versioning import looks_like_version


def register(add) -> None:
    # agtoosa policy ... (DEV-237)
    policy_p = add("policy", help="Repo-local boundary contract (.agtoosa/policy.yml): init, show, check, migrate")
    policy_sub = policy_p.add_subparsers(dest="policy_action")
    policy_sub.add_parser("init", help="Write a starter .agtoosa/policy.yml (never overwrites)")
    policy_sub.add_parser("migrate", help="Upgrade an older policy file to the current schema (keeps a .bak)")
    policy_show_p = policy_sub.add_parser("show", help="Show what the policy enforces and what is advisory")
    policy_show_p.add_argument("--json", action="store_true", help="Output as JSON")
    policy_check_p = policy_sub.add_parser("check", help="Evaluate one planned action; exit 2 when denied")
    policy_check_p.add_argument("kind", choices=["path", "command", "tool", "network"])
    policy_check_p.add_argument("value")
    policy_check_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa revert / debug / qa (DEV-231, DEV-229)
    revert_p = add("revert", help="Undo a story, phase or task by logical unit (dry-run unless --apply)")
    revert_p.add_argument("unit", help="DEV-n, DEV-n:Task 1.2 or DEV-n:phase-1")
    revert_p.add_argument("--apply", action="store_true", help="Create revert commits (never rewrites history)")
    revert_p.add_argument("--json", action="store_true", help="Output as JSON")
    debug_p = add("debug", help="Six-phase diagnosis loop with a recorded repro and regression test")
    debug_sub = debug_p.add_subparsers(dest="debug_action", required=True)
    d_start = debug_sub.add_parser("start", help="Open a debug session")
    d_start.add_argument("name")
    d_start.add_argument("--mode", choices=["quick", "deep"], default="quick", help="quick: phases 1-3; deep: all six plus instrumentation")
    d_start.add_argument("--problem", type=str, default="", help="One-line problem statement")
    d_phase = debug_sub.add_parser("phase", help="Complete a phase with notes")
    d_phase.add_argument("name")
    d_phase.add_argument("phase", type=int)
    d_phase.add_argument("notes")
    d_repro = debug_sub.add_parser("repro", help="Run and record the minimal repro (it must fail)")
    d_repro.add_argument("name")
    d_repro.add_argument("command")
    d_link = debug_sub.add_parser("link-test", help="Link the regression test (path or path::test)")
    d_link.add_argument("name")
    d_link.add_argument("test_id")
    d_inst = debug_sub.add_parser("instrument", help="Record instrumentation added (deep mode)")
    d_inst.add_argument("name")
    d_inst.add_argument("note")
    d_stat = debug_sub.add_parser("status", help="Show what the session still needs")
    d_stat.add_argument("name")
    for sub_p in (d_start, d_phase, d_repro, d_link, d_inst, d_stat):
        sub_p.add_argument("--json", action="store_true", help="Output as JSON")
    qa_p = add("qa", help="AC-mapped QA: plan, run, select regression tests by blast radius")
    qa_sub = qa_p.add_subparsers(dest="qa_action", required=True)
    qa_plan = qa_sub.add_parser("plan", help="Map acceptance criteria to test ids")
    qa_plan.add_argument("story")
    qa_plan.add_argument("--map", action="append", metavar="AC-n=TEST", help="Map a criterion to a test id (repeatable)")
    qa_plan.add_argument("--smoke", action="append", metavar="AC-n", help="Mark a criterion as part of the smoke set (repeatable)")
    qa_run = qa_sub.add_parser("run", help="Run the mapped tests; report AC coverage; capture defects as tasks")
    qa_run.add_argument("story")
    qa_run.add_argument("--smoke", action="store_true", help="Only the smoke set")
    qa_sel = qa_sub.add_parser("select", help="Pick regression tests in the blast radius of changed files")
    qa_sel.add_argument("files", nargs="*", help="Changed files (default: git working tree)")
    for sub_p in (qa_plan, qa_run, qa_sel):
        sub_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa verify ... (DEV-232)
    verify_p = add("verify", help="Run the numbered verifier gates: 1 plan, 2 drift, 3 evidence, 4 fingerprints, 5 release")
    verify_p.add_argument("gates", nargs="*", help="Gate names or numbers (default: all)")
    verify_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(verify_p)

    # agtoosa evidence ... (DEV-217)
    evidence_p = add("evidence", help="Four-state evidence per acceptance criterion: status, run, claim, check")
    evidence_sub = evidence_p.add_subparsers(dest="evidence_action")
    for name, text in (("status", "Show proven, contradicted, claimed and missing criteria"),
                       ("check", "Like status, but exit 1 unless every criterion is proven")):
        p_ = evidence_sub.add_parser(name, help=text)
        p_.add_argument("story")
        p_.add_argument("--json", action="store_true", help="Output as JSON")
    ev_run = evidence_sub.add_parser("run", help="Run a command (no shell) and record its exit code against a criterion")
    ev_run.add_argument("story")
    ev_run.add_argument("criterion", help="e.g. AC-1")
    ev_run.add_argument("test_command", help="Quoted command, e.g. 'python -m pytest tests/test_x.py -q'")
    ev_run.add_argument("--cite", action="append", default=[], metavar="FILE", help="Evidence file whose hash is recorded (repeatable)")
    ev_run.add_argument("--json", action="store_true", help="Output as JSON")
    ev_claim = evidence_sub.add_parser("claim", help="Record an assertion with no run; never counts as proof")
    ev_claim.add_argument("story")
    ev_claim.add_argument("criterion")
    ev_claim.add_argument("note")
    ev_claim.add_argument("--json", action="store_true", help="Output as JSON")


def register_stories(add) -> None:
    # agtoosa spec [target]
    spec_parser = add("spec", help="Query specs, or author them: spec new|quick|approve|amend|verify|clarify|checklist|analyze|drift")
    spec_parser.add_argument("target", nargs="?", default="all", help="Story ID (e.g. DEV-001), 'all' (default), or an action: new, quick, approve, amend, verify")
    spec_parser.add_argument("subject", nargs="*", help="Title for new/quick; story ID for approve/amend")
    spec_parser.add_argument("--goal", type=str, help="new/quick: what will be true when done")
    spec_parser.add_argument("--proof", type=str, help="new/quick: how success is shown")
    spec_parser.add_argument("--criterion", action="append", help="new/quick: acceptance criterion; repeat")
    spec_parser.add_argument("--task", action="append", help="new/quick: task slice; repeat")
    spec_parser.add_argument("--change", choices=["fix", "feature", "breaking"], help="new/quick: how large the change is; decides which version it fits")
    spec_parser.add_argument("--target-version", type=str, help="new/quick: the release it belongs to, or 'next' (default: the planned version that fits)")
    spec_parser.add_argument("--no-links", action="store_true", help="new/quick: do not look up linked code and tests in the graph")
    spec_parser.add_argument("--from-scan", type=str, metavar="SCAN_ID", help="new: start from a suggestion in this scan (needs --item)")
    spec_parser.add_argument("--item", type=str, metavar="SCAN-n", help="new: which suggestion to use, e.g. SCAN-001")
    spec_parser.add_argument("--by", nargs="?", const="", default=None, type=str,
                             help="approve: who is approving (optional; defaults to git user.name or the OS user, bare --by uses the default)")
    spec_parser.add_argument("--note", type=str, help="amend: what changed and why")
    spec_parser.add_argument("--diff", type=str, help="drift: Git base ref to compare against (default: HEAD)")
    spec_parser.add_argument("--junit", type=str, help="drift: JUnit XML results; a failing proving test fails its criterion")
    spec_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa ship [story]
    ship_parser = add("ship", help="Verify proof graph and ship story or full repository release gate")
    ship_parser.add_argument("story", nargs="?", default="all", help="Story ID to verify and ship, a planned version such as 0.2.0 to release, 'follow-up' for failed checks and unfinished releases, or 'all' (default: all)")
    ship_parser.add_argument("extra", nargs="?", default=None, help="With `ship retro`: the story id")
    ship_parser.add_argument("--release", action="store_true", help="Ship phase: readiness, changelog entry, spec archive and plan update in one run")
    ship_parser.add_argument("--readiness", action="store_true", help="Show what blocks the story without shipping; with 'all', run the project launch checklist")
    ship_parser.add_argument("--release-version", type=str, default=None, help="Changelog heading version (default: Unreleased)")
    ship_parser.add_argument("--deploy", action="store_true", help="After --release, run .agtoosa/ship.yml deploy hook (person at a terminal, explicit confirmation)")
    ship_parser.add_argument("--json", action="store_true", help="Output ship verification as JSON")
    ship_parser.add_argument("--strict", action="store_true", help="Enforce strict zero-warning policy on shipping")
    ship_parser.add_argument("--require-evidence", action="store_true", help="Also require a test or evidence link ('verifies' or 'evidenced_by') on each story's criteria or tasks")

    # agtoosa next ... (DEV-225)
    next_p = add("next", help="Pick the active story and run exactly one lifecycle phase (spec, build, review, fix, ship)")
    next_p.add_argument("mode", nargs="?", choices=["dry", "pick", "fix", "test", "docs", "auto", "step"],
                        help="dry: show the decision without running it; pick: list backlog candidates; fix, test, docs: tributary routing; auto: dispatch the approved story to a review-ready branch; step: say what one plain request allows next")
    next_p.add_argument("words", nargs="*", help="step: the person's request")
    next_p.add_argument("--release-facts", help="step: a JSON file of what you read from the remote; says whether the tag may be pushed")
    next_p.add_argument("--file", action="append", default=[], help="step: a file the change touches; repeat")
    next_p.add_argument("--need", action="append", default=[], help="step: an external effect the work needs (commit, push, spend, deploy, publish); repeat")
    next_p.add_argument("--authorized", action="append", default=[], help="step: an effect the person has said yes to; repeat")
    next_p.add_argument("--edited", action="store_true", help="step: the change has been made")
    next_p.add_argument("--verification", choices=["passed", "failed"], help="step: the real result of the checks")
    next_p.add_argument("--attempts", type=int, default=0, help="step: failed check runs so far")
    next_p.add_argument("--reconciled", action="store_true", help="step: the graph and records are up to date")
    next_p.add_argument("--story", type=str, help="Route a specific story instead of the highest-priority one")
    next_p.add_argument("--hint", action="store_true", help="Print one line with the next command and why; runs nothing")
    next_p.add_argument("--limit", type=int, default=10, help="Candidates to list with 'pick' (default: 10)")
    next_p.add_argument("--json", action="store_true", help="Output the decision as JSON")
    next_p.add_argument("--explain", action="store_true", help="Also show how the next step was chosen")
    next_p.add_argument("--no-refresh", action="store_true", help="Skip the changed-file check and use the stored graph snapshot")
    next_p.add_argument("--test", type=str, help="With 'auto': test command for dispatched runs")
    next_p.add_argument("--agent", type=str, help="With 'auto': adapter name from .agtoosa/dispatch.json")
    next_p.add_argument("--parallel", type=int, help="With 'auto': how many runs at once")
    next_p.add_argument("--until", choices=["release", "backlog-empty"],
                        help="Opt into verified multi-story delivery with next auto")
    next_p.add_argument("--run", help="Local automation run ID for checkpoints and controls")
    next_p.add_argument("--delivery-driver", help="Absolute path to a trusted external evidence and release executable")


def dispatch(args, workspace_root, *, run):
    if args.command == "spec":
        from agtoosa.cli.spec_cmd import ACTIONS, cmd_spec_authoring
        if args.target in ACTIONS:
            return cmd_spec_authoring(args, workspace_root)
        if args.subject:
            print(f"❌ Unexpected argument(s): {' '.join(args.subject)}")
            return 2
        from agtoosa.cli.lifecycle_cmd import cmd_lifecycle_spec
        return cmd_lifecycle_spec(args, workspace_root)
    elif args.command == "revert":
        from agtoosa.cli.phase_cmds import cmd_revert
        return cmd_revert(args, workspace_root)
    elif args.command == "debug":
        from agtoosa.cli.phase_cmds import cmd_debug
        return cmd_debug(args, workspace_root)
    elif args.command == "qa":
        from agtoosa.cli.phase_cmds import cmd_qa
        return cmd_qa(args, workspace_root)
    elif args.command == "ship" and args.story == "follow-up":
        from agtoosa.cli.phase_cmds import cmd_ship_follow_up
        return cmd_ship_follow_up(args, workspace_root)
    elif args.command == "ship" and "." in args.story and looks_like_version(args.story):
        from agtoosa.cli.release_cmd import cmd_ship_version
        return cmd_ship_version(args, workspace_root)
    elif args.command == "ship" and (args.story == "retro" or args.release or args.readiness or args.deploy):
        from agtoosa.cli import phase_cmds
        return phase_cmds.cmd_ship_readiness(args, workspace_root) if args.readiness else phase_cmds.cmd_ship_phase(args, workspace_root)
    elif args.command == "ship":
        from agtoosa.cli.lifecycle_cmd import cmd_lifecycle_ship
        return cmd_lifecycle_ship(args, workspace_root)
    elif args.command == "next" and args.mode == "step":
        from agtoosa.cli.phase_cmds import cmd_request_step
        return cmd_request_step(args, workspace_root)
    elif args.command == "next":
        if args.words:
            print(f"❌ Unexpected argument(s): {' '.join(args.words)}")
            return 2
        from agtoosa.cli.next_cmd import cmd_next
        return cmd_next(args, workspace_root, run=run)
    elif args.command == "verify":
        from agtoosa.cli.verify_cmd import cmd_verify
        return cmd_verify(args, workspace_root)
    elif args.command == "evidence":
        from agtoosa.cli.evidence_cmd import cmd_evidence
        return cmd_evidence(args, workspace_root)
    elif args.command == "policy":
        from agtoosa.cli.policy_cmd import cmd_policy
        return cmd_policy(args, workspace_root)
    return NotImplemented
