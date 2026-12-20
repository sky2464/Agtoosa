"""Capture the parsed argparse namespace for a CLI command so a test can call its handler directly (DEV-272)."""

from pathlib import Path


def capture_args(monkeypatch, module, name, argv, workspace):
    """Run ``main`` with ``module.name`` stubbed, restore it, and return the namespace and root it received."""
    from agtoosa.cli.main import main

    original = getattr(module, name)
    seen = []

    def stub(args, root):
        seen.append((args, root))
        return 0

    monkeypatch.setattr(module, name, stub)
    try:
        main(["-C", str(workspace), *argv])
    finally:
        monkeypatch.setattr(module, name, original)
    assert seen, f"{name} was not dispatched for {argv}"
    return seen[0]


def make_workspace(root: Path, build_graph: bool = False) -> Path:
    """A small git workspace with one Python module, a Master-Plan and one build-ready spec."""
    import subprocess

    (root / "a.py").write_text("def alpha():\n    return beta()\n\n\ndef beta():\n    return 1\n", encoding="utf-8")
    specs = root / "docs" / "specs"
    specs.mkdir(parents=True)
    (root / "docs" / "Master-Plan.md").write_text(
        "# Plan\n\n## Next Development Queue\n\n| # | Story | Title | Issue | Spec |\n|---|---|---|---|---|\n"
        "| 1 | DEV-001 | Demo | — | [spec](specs/spec-DEV-001-demo.md) |\n", encoding="utf-8")
    (specs / "spec-DEV-001-demo.md").write_text(
        "# DEV-001: Demo\n\n> **Status:** Build-ready\n\n## 2. Acceptance Criteria\n\n- **AC-1**: works\n\n## 3. Tasks\n\n- [ ] **Task 1.1**: do it\n",
        encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "DEV-001 init"], check=True)
    if build_graph:
        from agtoosa.cli.main import main

        main(["-C", str(root), "graph", "build"])
    return root
