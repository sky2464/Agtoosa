"""Compose the CLI in help order without adding dispatch metadata to parsed arguments."""

import argparse
from functools import partial

from agtoosa import __version__
from agtoosa.cli.commands import (
    agents, autonomy, delivery, exploration, graph, onboarding, operations, project, quality,
    runtime, tooling, workflow, workspace,
)


def build_parser(*, run, version, update):
    """Pair each root command with its domain while argparse owns nested parsing."""
    parser = argparse.ArgumentParser(
        prog="agtoosa",
        description="AgToosa: Unified Graph-Native Engineering Operating System"
    )
    parser.add_argument(
        "-v", "--version", action="version", version=f"agtoosa {__version__}"
    )
    parser.add_argument(
        "-C", "--workspace", type=str, default=".", help="Target workspace root (default: current directory)"
    )

    subparsers = parser.add_subparsers(dest="command", help="Available command families")
    routes = {}

    def add_for(handler):
        def add(name, **options):
            command = subparsers.add_parser(name, **options)
            routes[name] = handler
            return command
        return add

    def show_help(args, workspace_root):
        from agtoosa.cli import help_cmd
        print(help_cmd.full_help(subparsers.choices) if args.topic == "all" else help_cmd.short_help())
        return 0

    # Keep the historical order in usage text and argparse errors, including aliases.
    graph.register(add_for(graph.dispatch))
    project.register(add_for(project.dispatch))
    operations.register(add_for(operations.dispatch))
    tooling.register(add_for(tooling.dispatch))
    delivery.register(add_for(delivery.dispatch))
    workspace.register(add_for(workspace.dispatch))
    operations.register_checks(add_for(operations.dispatch))
    onboarding.register(add_for(onboarding.dispatch))
    exploration.register(add_for(exploration.dispatch))
    agents.register(add_for(agents.dispatch))
    story_command = add_for(partial(workflow.dispatch, run=run))
    workflow.register(story_command)
    agents.register_hooks(add_for(agents.dispatch))
    quality.register(add_for(quality.dispatch))

    # agtoosa version
    version_parser = add_for(version)("version", help="Display version and runtime diagnostic information")
    version_parser.add_argument("--json", action="store_true", help="Output diagnostic information as JSON")

    workflow.register_stories(story_command)
    runtime.register(add_for(runtime.dispatch))
    autonomy.register(add_for(autonomy.dispatch))

    # agtoosa update / upgrade
    for name, text in (("update", "Update AgToosa to the newest checked release on GitHub"), ("upgrade", "Alias for update")):
        update_p = add_for(update)(name, help=text)
        update_p.add_argument("--allow-unverified", action="store_true", help="Install even when the release has no usable checksum")
        update_p.add_argument("--accept-breaking", action="store_true", help="Install a version that may need changes in your projects")
        update_p.add_argument("--check", action="store_true", help="Inspect versions and pending repairs without changes")
        consent = update_p.add_mutually_exclusive_group()
        consent.add_argument("--confirm", action="store_true", help="Ask once before installation and migration")
        consent.add_argument("--yes", action="store_true", help="Run unattended without bypassing safety checks")
        update_p.add_argument("--no-migrate", action="store_true", help="Update only the tool")
        ids = update_p.add_mutually_exclusive_group()
        ids.add_argument("--convert-ids", action="store_true", help="Convert custom criterion IDs to AC-n")
        ids.add_argument("--keep-legacy-ids", action="store_true", help="Keep criterion IDs (the default)")
        update_p.add_argument("--skip-case-fix", action="store_true", help="Preserve tracked path casing")
        update_p.add_argument("--keep-legacy-hooks", action="store_true", help="Leave hook settings unchanged")

    help_p = add_for(show_help)("help", help="Show the six commands, or 'help all' for every command")
    help_p.add_argument("topic", nargs="?", choices=["all"])
    return parser, routes
