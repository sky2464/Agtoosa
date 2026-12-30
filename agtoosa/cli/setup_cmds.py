"""skills, global and state commands (DEV-209, 211, 216, 222)."""

import sys
from pathlib import Path
from typing import Any

from agtoosa.workflow import adapters as ad
from agtoosa.workflow import global_install as gi
from agtoosa.workflow import skill_library as sl
from agtoosa.workflow import state_location as loc


def _fail(msg: str) -> int:
    print(f"❌ {msg}", file=sys.stderr)
    return 3


def cmd_skills(args: Any, root: Path) -> int:
    try:
        act = args.skills_action
        if act == "list":
            have = set(sl.installed(root))
            for n, s in sorted(sl.LIBRARY.items()):
                print(f"{'●' if n in have else '○'} {n}: {s['description']}")
        elif act == "show":
            if not args.names or args.names[0] not in sl.LIBRARY:
                return _fail("name a skill from `agtoosa skills list`")
            print(sl.render(args.names[0]), end="")
        elif act == "detect":
            print("Stacks: " + (", ".join(sl.detect_stacks(root)) or "none found"))
            print("Matching skills: " + ", ".join(sl.select(root)))
        else:
            names = args.names if act == "install" and args.names else sl.select(root)
            if act == "generate" and args.dry_run:
                print("Would install: " + ", ".join(names))
            else:
                print("✅ Wrote " + ", ".join(sl.install(root, names)))
    except sl.SkillError as exc:
        return _fail(str(exc))
    return 0


def cmd_global(args: Any, root: Path) -> int:
    home = Path(args.home) if args.home else Path.home()
    try:
        if args.global_action == "status":
            for pid, v in gi.status(home).items():
                print(f"{'✅' if v['installed'] else '○'} {pid}: ~/{v['file']}")
        elif args.global_action == "uninstall":
            print("Removed the managed block from: " + (", ".join(gi.uninstall(home)) or "nothing"))
        else:
            platforms = gi.detect() if args.detected else (args.platform or list(gi.GLOBAL_FILES))
            res = gi.install(home, platforms)
            print("✅ Installed: " + (", ".join(res["installed"]) or "nothing"))
            if res["no_global_file"]:
                print("No user-level file exists for: " + ", ".join(res["no_global_file"]) + " (use per-repo `agtoosa adapters install`)")
    except ad.AdapterError as exc:
        return _fail(str(exc))
    return 0


def cmd_state(args: Any, root: Path) -> int:
    try:
        if args.state_action == "status":
            st = loc.status(root)
            print(f"State: {st['mode']}" + (f" -> {st['target']}" if st["target"] else ""))
        elif args.state_action == "externalize":
            if not args.folder:
                return _fail("give a folder outside the repository")
            print(f"✅ State now lives in {loc.externalize(root, Path(args.folder))}")
        else:
            print(f"✅ State is back in {loc.internalize(root)}")
    except loc.LocationError as exc:
        return _fail(str(exc))
    return 0


def cmd_install(args: Any, root: Path) -> int:
    """`agtoosa install [--platform P ...] [--project] [--home DIR]` (DEV-323)."""
    platforms = list(args.platform or [])
    try:
        if args.project:
            res = gi.install_project(root, platforms)
            print("✅ Installed: " + (", ".join(res["installed"]) or "nothing"))
            if res["git_add_hint"]:
                print(f"   Commit them to share with the team: {res['git_add_hint']}")
            return 0
        home = Path(args.home) if args.home else Path.home()
        res = gi.install(home, platforms or list(gi.GLOBAL_FILES))
        print("✅ Installed: " + (", ".join("~/" + r for r in res["installed"]) or "nothing"))
        if res["no_global_file"]:
            print("No user-level file exists for: " + ", ".join(res["no_global_file"])
                  + " (run `agtoosa install --project --platform ...` instead)")
    except ad.AdapterError as exc:
        return _fail(str(exc))
    return 0


def cmd_uninstall(args: Any, root: Path) -> int:
    """`agtoosa uninstall [--platform P ...] [--project]`: remove only the managed blocks (DEV-323)."""
    try:
        if args.project:
            removed = ad.uninstall(root, list(args.platform or []) or None)
        else:
            removed = gi.uninstall(Path(args.home) if args.home else Path.home())
    except ad.AdapterError as exc:
        return _fail(str(exc))
    print("Removed the managed block from: " + (", ".join(removed) or "nothing"))
    if args.project:
        print("To remove the whole setup (skills, hooks, MCP server, state): agtoosa offboard")
    return 0
