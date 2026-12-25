"""DEV-314: the GitHub Action works in any repository."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ACTION = (ROOT / "action.yml").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github" / "workflows" / "agtoosa-ci-gate.yml").read_text(encoding="utf-8")


def _run_blocks(text):
    """The body of every ``run: |`` block."""
    blocks, current = [], None
    for line in text.splitlines():
        if re.match(r"^\s*run: \|\s*$", line):
            current = []
            blocks.append(current)
            indent = None
            continue
        if current is not None:
            if line.strip() and indent is None:
                indent = len(line) - len(line.lstrip())
            if line.strip() and len(line) - len(line.lstrip()) < (indent or 0):
                current = None
                continue
            current.append(line)
    return ["\n".join(b) for b in blocks]


def _project(tmp_path, name, cycle):
    repo = tmp_path / name
    repo.mkdir()
    (repo / "package.json").write_text('{"name": "x"}\n', encoding="utf-8")
    (repo / "a.js").write_text(("const b = require('./b.js');\n" if cycle else "") + "module.exports = 1;\n",
                               encoding="utf-8")
    (repo / "b.js").write_text("const a = require('./a.js');\nmodule.exports = 2;\n", encoding="utf-8")
    for cmd in (["init", "-q"], ["add", "."],
                ["-c", "user.email=t@e", "-c", "user.name=t", "commit", "-qm", "f", "--no-verify"]):
        subprocess.run(["git", *cmd], cwd=repo, check=True, capture_output=True)
    return repo


def _gate(repo, env_extra, monkeypatch):
    from agtoosa.cli.main import main
    for key, value in env_extra.items():
        monkeypatch.setenv(key, value)
    assert main(["-C", str(repo), "graph", "build"]) == 0
    return main(["-C", str(repo), "ci", "review", "--base-ref", "HEAD"])


@pytest.mark.parametrize("cycle,verdict,code", [(False, "APPROVED", 0), (True, "BLOCKED", 1)])
def test_verdict_is_written_for_github(tmp_path, monkeypatch, cycle, verdict, code):
    # DEV-314 AC-3
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    out = tmp_path / "github_output"
    out.write_text("earlier=1\n", encoding="utf-8")
    repo = _project(tmp_path, "proj", cycle)
    assert _gate(repo, {"GITHUB_OUTPUT": str(out)}, monkeypatch) == code
    assert out.read_text(encoding="utf-8") == f"earlier=1\nverdict={verdict}\n"


def test_no_output_file_without_github(tmp_path, monkeypatch):
    # DEV-314 AC-3
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    repo = _project(tmp_path, "proj", False)
    assert _gate(repo, {}, monkeypatch) == 0
    assert not list(tmp_path.glob("github_output*"))


def test_action_installs_itself_and_never_the_caller():
    # DEV-314 AC-1 AC-2
    assert 'python -m pip install "$ACTION_PATH"' in ACTION
    assert "ACTION_PATH: ${{ github.action_path }}" in ACTION
    assert "pip install -e" not in ACTION
    assert "python -m agtoosa" not in ACTION
    assert 'agtoosa -C "$AGTOOSA_WORKSPACE"' in ACTION
    assert "AGTOOSA_WORKSPACE: ${{ inputs.workspace }}" in ACTION


def test_inputs_reach_the_shell_only_through_env():
    # DEV-314 AC-4
    blocks = _run_blocks(ACTION)
    assert len(blocks) == 3
    for body in blocks:
        assert "${{" not in body, body
    assert "--github-token" not in ACTION
    assert "value: ${{ steps.agtoosa-gate.outputs.verdict }}" in ACTION
    assert "id: agtoosa-gate" in ACTION


def test_hostile_base_ref_is_text(tmp_path):
    # DEV-314 AC-4
    gate = next(b for b in _run_blocks(ACTION) if "ci review" in b)
    canary = tmp_path / "pwned"
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "agtoosa").write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ARGS_OUT"\n', encoding="utf-8")
    (fake / "agtoosa").chmod(0o755)
    env = {"PATH": f"{fake}:/usr/bin:/bin", "ARGS_OUT": str(tmp_path / "args"),
           "AGTOOSA_WORKSPACE": ".", "AGTOOSA_BASE_REF": f"main; touch {canary} $(touch {canary})",
           "AGTOOSA_STRICT": "true", "AGTOOSA_POST_COMMENT": "false", "AGTOOSA_OUTPUT_COMMENT": "c.md"}
    if sys.platform.startswith("win"):
        pytest.skip("needs a POSIX shell")
    subprocess.run(["bash", "-c", gate], env=env, check=True)
    assert not canary.exists()
    args = (tmp_path / "args").read_text(encoding="utf-8").splitlines()
    assert args[args.index("--base-ref") + 1] == env["AGTOOSA_BASE_REF"]
    assert "--strict" in args and "--post-comment" not in args


def test_ci_proves_the_action_on_a_node_project():
    # DEV-314 AC-1 AC-2 AC-3
    assert "action-in-another-repo:" in WORKFLOW
    assert "path: action" in WORKFLOW
    assert WORKFLOW.count("uses: ./action") == 2
    assert "node-clean" in WORKFLOW and "node-cycle" in WORKFLOW
    assert '"$CLEAN_VERDICT" = "APPROVED"' in WORKFLOW
    assert '"$CYCLE_VERDICT" = "BLOCKED"' in WORKFLOW
    assert "continue-on-error: true" in WORKFLOW
    assert "architecture-review:" in WORKFLOW and "uses: ./\n" in WORKFLOW


def test_docs_have_a_workflow_to_copy():
    # DEV-314 AC-5
    docs = (ROOT / "docs" / "power-users.md").read_text(encoding="utf-8")
    example = docs.split("```yaml", 1)[1].split("```", 1)[0]
    assert "pull_request:" in example and "pull_request_target" not in docs
    assert "fetch-depth: 0" in example
    for perm in ("contents: read", "pull-requests: write", "issues: write"):
        assert perm in example
    assert "uses: sky2464/Agtoosa@v0.0.6" in example
    assert "commit hash" in docs
