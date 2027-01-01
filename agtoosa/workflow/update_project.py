"""Preflight a single workspace and hand its exact plan to the installed tool."""
import json
import subprocess
import sys

from agtoosa.workflow import legacy_migrate


def preview(root, options):
    if not root.is_dir():
        raise ValueError("workspace does not exist")
    docs = next((d for d in root.iterdir() if d.name.lower() == "docs" and d.is_dir()), None)
    known = (root / ".agtoosa").is_dir()
    if docs and not known:
        known = any(p.name.lower() == "master-plan.md" or p.name.lower().startswith("agtoosa_")
                    for p in docs.iterdir()) or any((docs / "specs").glob("spec-DEV-*.md"))
    if not known:
        return []
    return legacy_migrate.plan(root, **options)


def summary(ops):
    print(f"Pending project operations: {len(ops)}")
    for op in ops:
        print(f"  {op['op']} {op.get('src', '')} -> {op['dst']} {op.get('mapping', op.get('actions', ''))}")
    if ops:
        print("Backup: .agtoosa/migrations/<id>/backup")


def consent():
    if not sys.stdin.isatty():
        return False
    try:
        return input("Proceed with this update and project plan? [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def apply_checked(root, expected, options):
    if preview(root, options) != expected:
        raise ValueError("project plan changed; run update --check again")
    result = legacy_migrate.apply(root, expected=expected, **options)
    print(f"Migration {result['id']}; undo with: agtoosa migrate revert {result['id']}")


def installed(root, version, expected, options):
    # A replaced venv must not keep using the old interpreter's in-memory modules.
    program = """
import json, sys
from pathlib import Path
from agtoosa import __version__
if __version__ != sys.argv[1]:
    sys.exit("installed version mismatch; project untouched")
from agtoosa.workflow.update_project import apply_checked
try:
    apply_checked(Path(sys.argv[2]), **json.load(sys.stdin))
except Exception as exc:
    sys.exit(str(exc))
"""
    run = subprocess.run([sys.executable, "-I", "-B", "-c", program, version, str(root.resolve())],
                         input=json.dumps({"expected": expected, "options": options}),
                         text=True, encoding="utf-8", errors="replace", capture_output=True)
    if run.returncode:
        raise ValueError(f"installer completed for {version}; project migration stopped: {run.stderr.strip()}. "
                         "Inspect the project and run agtoosa update --check before retrying.")
    print(run.stdout.strip())
