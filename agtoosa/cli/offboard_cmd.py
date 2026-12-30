"""``agtoosa offboard``: list what setup added to a project, then remove it after a yes (DEV-344)."""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import offboard as ob

ACTIONS = {"delete": "remove", "edit": "edit", "move": "move to the backup", "unlink": "remove"}


def _listing(view: ob.Survey) -> List[str]:
    groups: Dict[str, List[ob.Item]] = {}
    for item in view.items:
        groups.setdefault(item.group, []).append(item)
    lines: List[str] = []
    for name, items in groups.items():
        lines += ["", f"  {name}"]
        if name in (ob.SKILLS, ob.COMMANDS):
            folders: Dict[str, List[str]] = {}
            for item in items:
                path = Path(item.path)
                folder, label = (path.parent.parent, path.parent.name) if name == ob.SKILLS else (path.parent, path.name.split(".")[0])
                folders.setdefault(folder.as_posix(), []).append(label)
            lines += [f"    remove {folder}/ ({len(labels)}): {', '.join(labels)}" for folder, labels in folders.items()]
        else:
            lines += [f"    {ACTIONS[i.action]} {i.path}" + (f" ({i.note})" if i.note else "") for i in items]
    if view.kept:
        lines += ["", "  Left alone"] + [f"    {k['path']}: {k['why']}" for k in view.kept]
    return lines


def cmd_offboard(args: Any, root: Path) -> int:
    root = root.resolve()
    try:
        view = ob.survey(root)
        if not view.items:
            print(json.dumps({"removed": False, **view.to_dict()}) if args.json else f"No Agtoosa setup found in {root}")
            return 0
        go = args.yes and not args.dry_run
        if not args.json:
            print(f"Agtoosa's setup in {root}:")
            print("\n".join(_listing(view)) + "\n")
            if not go and not args.dry_run and sys.stdin.isatty() and sys.stdout.isatty():
                try:
                    go = input("Remove all of this? A backup is kept outside the project. [y/N]\n> ").strip().lower() in ("y", "yes")
                except EOFError:
                    go = False
        if not go:
            print(json.dumps({"removed": False, **view.to_dict()}, indent=2) if args.json
                  else "Nothing was changed. To remove it, a person can run: agtoosa offboard --yes")
            return 0
        done = ob.remove(root, view, Path(args.backup_dir) if args.backup_dir else None)
    except (ob.OffboardError, OSError) as exc:
        print(json.dumps({"removed": False, "error": str(exc)}) if args.json else f"❌ {exc}", file=sys.stdout if args.json else sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"removed": True, **done, **view.to_dict()}, indent=2))
        return 0
    print(f"✅ Agtoosa's setup is out of this project. Backup: {done['backup']}")
    print(f'   To put it back: cp -R "{done["files"]}/." "{root}/"')
    if (root / ".git").exists():
        print("   Files that were in git now show as changes: check git status, then commit.")
    print("   The agtoosa command itself is still installed for your other projects.")
    return 0
