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


def _uninstall_preview(shown) -> list:
    from agtoosa.cli.offboard_cmd import _listing
    lines = [f"This project ({shown.root}):"]
    lines += _listing(shown.project) if shown.project.items else ["  nothing from AgToosa here"]
    if "global" in shown.scope:
        lines += ["", f"Home folder ({shown.home}), managed blocks only:"]
        lines += [f"  edit {rel}" for rel in shown.global_files] or ["  nothing from AgToosa here"]
    if shown.tool:
        how = "run last" if shown.tool_runs else "printed for you to run"
        lines += ["", f"The tool itself ({how}):", f"  {shown.tool}"]
    return lines


def cmd_uninstall(args: Any, root: Path) -> int:
    """`agtoosa uninstall`: this project by default; `--global`, `--tool` or `--all` for more (DEV-407)."""
    import json
    from agtoosa.workflow import uninstall as un
    if getattr(args, "project", False) and not args.json:
        print("Note: --project is the default now; it is no longer needed.")
    if args.platform and not args.json:
        print("Note: --platform is ignored; the whole AgToosa setup is removed.")
    scope = un.scope_of(args.global_ or bool(args.home), args.tool, args.all)
    try:
        shown = un.plan(root, Path(args.home) if args.home else Path.home(), scope)
        if shown.empty:
            if args.json:
                print(json.dumps({"removed": False, **shown.to_dict()}))
            else:
                print(f"No AgToosa setup found in {shown.root}" + ("" if scope else
                      ". For the home folder or the tool itself: agtoosa uninstall --global, --tool or --all"))
            return 0
        go = args.yes and not args.dry_run
        if not args.json:
            print("\n".join(_uninstall_preview(shown)) + "\n")
            if not go and not args.dry_run and sys.stdin.isatty() and sys.stdout.isatty():
                try:
                    go = input("Remove all of this? A backup is kept. [y/N]\n> ").strip().lower() in ("y", "yes")
                except EOFError:
                    go = False
        if not go:
            print(json.dumps({"removed": False, **shown.to_dict()}, indent=2) if args.json
                  else "Nothing was changed. To remove it, a person can run: agtoosa uninstall --yes"
                  + "".join(f" --{s}" for s in sorted(scope)))
            return 0
        done = un.run(shown, Path(args.backup_dir) if args.backup_dir else None)
    except (un.UninstallError, OSError) as exc:
        print(json.dumps({"removed": False, "error": str(exc)}) if args.json else f"❌ {exc}",
              file=sys.stdout if args.json else sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"removed": True, **shown.to_dict(), "result": done}, indent=2))
        return 0
    if done["project"]:
        print(f"Project backup: {done['project']['backup']}")
    if done["global"]:
        print(f"Home folder backup: {done['global']['backup']}")
    if done["tool"] and not done["tool"]["ran"]:
        print(f"To remove the tool, run: {done['tool']['command']}")
    print("✅ Removed" + (" and uninstalled the tool" if done["tool"] and done["tool"]["ran"] else ""))
    return 0
