"""Operator controls for unattended work."""

import json
import sys

from agtoosa.workflow import autonomy


def register(add):
    parser = add("autonomy", help="Configure automation permissions and inspect or control runs")
    commands = parser.add_subparsers(dest="action", required=True)
    configure = commands.add_parser("set")
    configure.add_argument("mode", choices=autonomy.MODES)
    configure.add_argument("--scope", choices=autonomy.SCOPES, default="repository")
    configure.add_argument("--allow", action="append", choices=autonomy.GRANTS, default=[])
    configure.add_argument("--story")
    configure.add_argument("--run")
    for action in ("status", "pause", "resume", "stop", "checkpoint", "notifications"):
        sub = commands.add_parser(action)
        sub.add_argument("--run", default="default")
        if action == "status":
            sub.add_argument("--story")


def dispatch(args, workspace_root):
    try:
        run = args.run
        if args.action == "set":
            if (args.scope == "run") != (run is not None):
                raise ValueError("Specify --run only with --scope run")
            run = "default" if run is None else run
            autonomy.set_policy(workspace_root, args.mode, scope=args.scope, story=args.story,
                                run=run, permissions=args.allow)
        elif args.action in ("pause", "resume", "stop"):
            autonomy.control(workspace_root, args.action, run=run)
        if args.action == "checkpoint":
            result = autonomy.load_checkpoint(workspace_root, run=run)
        elif args.action == "notifications":
            result = autonomy.notifications(workspace_root, run=run)
        else:
            result = autonomy.get_policy(workspace_root, story=getattr(args, "story", None), run=run)
        print(json.dumps(result))
        return 0
    except (ValueError, OSError) as exc:
        print(f"Autonomy: {exc}", file=sys.stderr)
        return 1
