"""DEV-304: instruction files and architectural memory."""

import datetime
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from agtoosa.cli import lifecycle_cmd
from agtoosa.core import agent_rules as ar
from agtoosa.core.context_compiler import ContextCompiler
from agtoosa.core.model import Node, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.review.memory import ArchitecturalMemory
from agtoosa.security import approvals, policy
from agtoosa.workflow import adapters, agent_memory, devtools, doctor, instruction_audit


def write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def snapshot(root: Path):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def bank(root: Path) -> ArchitecturalMemory:
    return ArchitecturalMemory(GraphStore(root / ".agtoosa" / "graph.db"), root)


# DEV-304 AC-1 AC-2
@pytest.mark.parametrize("install", [
    lambda root: ar.AgentWorkflowEnforcer(root).install_all(),
    lambda root: ar.AgentWorkflowEnforcer(root).install_all(targets=["agents", "claude"]),
    lambda root: adapters.install(root),
])
def test_setup_imports_agents_md_instead_of_hiding_it(tmp_path, install):
    write(tmp_path, "AGENTS.md", "# Team rules\n\n- Use pnpm, never npm.\n")
    install(tmp_path)
    claude = (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")
    assert "@AGENTS.md" in claude and ar.RULES_START_TAG not in claude
    assert "Use pnpm" in (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert ar.AgentWorkflowEnforcer(tmp_path).get_status()["files"]["CLAUDE.md"]
    assert devtools.parity(tmp_path)["consistent"]
    before = (claude, (tmp_path / "AGENTS.md").read_text(encoding="utf-8"))
    install(tmp_path)
    assert before == ((tmp_path / "CLAUDE.md").read_text(encoding="utf-8"), (tmp_path / "AGENTS.md").read_text(encoding="utf-8"))


# DEV-304 AC-1
def test_claude_only_setup_imports_and_adds_the_rules(tmp_path):
    write(tmp_path, "AGENTS.md", "- Use pnpm.\n")
    ar.AgentWorkflowEnforcer(tmp_path).install_all(targets=["claude"])
    claude = (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")
    assert "@AGENTS.md" in claude and claude.count(ar.RULES_START_TAG) == 1


# DEV-304 AC-3 AC-4 AC-5
def test_audit_reports_problems_and_changes_nothing(tmp_path):
    write(tmp_path, "AGENTS.md", "- Use tabs\n")
    write(tmp_path, "CLAUDE.md", "- Never use tabs\n- Run the tests\n- Run the tests\n- See @docs/gone.md and `src/gone.py`\n"
          "- Keep `src/here.py`, mail @someone, use `@types/node` and `.agtoosa/graph.db`\n" + "filler\n" * 205)
    write(tmp_path, "src/here.py", "")
    before = snapshot(tmp_path)
    problems = instruction_audit.audit(tmp_path)
    assert snapshot(tmp_path) == before
    assert sorted(p["kind"] for p in problems) == ["duplicate", "import", "path", "shadowed", "size"]
    check = doctor.check_instructions(tmp_path)
    assert check["status"] == "warn" and "AGENTS.md is not imported" in check["message"]


# DEV-304 AC-4
def test_audit_compares_files_loaded_together(tmp_path):
    write(tmp_path, "AGENTS.md", "- Use tabs\n")
    write(tmp_path, "CLAUDE.md", "@AGENTS.md\n\n- Never use tabs\n")
    [problem] = instruction_audit.audit(tmp_path)
    assert problem["kind"] == "conflict" and "CLAUDE.md:3" in problem["text"] and "AGENTS.md:1" in problem["text"]


# DEV-304 AC-4
def test_fresh_setup_passes_the_audit(tmp_path):
    ar.AgentWorkflowEnforcer(tmp_path).install_all()
    assert doctor.check_instructions(tmp_path)["status"] == "ok"


# DEV-304 AC-6 AC-7
def test_scoped_rules_reach_only_matching_packs(tmp_path):
    memory = bank(tmp_path)
    memory.remember("Validate every request body", paths=["src/api/**/*.py"])
    memory.remember("Parsers never touch the network", domain="parser")
    assert memory.get_relevant_rules("Billing screen", ["src/ui/page.py"]) == []
    assert memory.get_relevant_rules("Billing screen", ["src/api/v1/pay.py"]) == ["Validate every request body"]
    memory.store.insert_batch([Node(id="DEV-9", name="Billing screen", node_type=NodeType.STORY, path="docs/s.md")], [])
    pack = ContextCompiler(memory.store, tmp_path).compile_context("DEV-9")
    assert "Architectural Invariants" not in pack
    memory.remember("Keep pages small")
    assert "Keep pages small" in ContextCompiler(memory.store, tmp_path).compile_context("DEV-9")


# DEV-304 AC-8
def test_rules_survive_a_deleted_database_and_legacy_rules_are_copied(tmp_path):
    memory = bank(tmp_path)
    memory.store.insert_batch([Node(id="concept:memory:old", name="old", node_type=NodeType.CONCEPT, path=".agtoosa/memory",
                                    docstring="Old database rule", metadata={"kind": "architectural_memory"})], [])
    memory.remember("Committed rule")
    text = (tmp_path / "docs" / "architecture-rules.md").read_text(encoding="utf-8")
    assert "Old database rule" in text and "Committed rule" in text
    shutil.rmtree(tmp_path / ".agtoosa")
    assert [r["rule"] for r in bank(tmp_path).reflect()] == ["Old database rule", "Committed rule"]


# DEV-304 AC-8
def test_the_rules_file_is_the_truth(tmp_path):
    memory = bank(tmp_path)
    memory.remember("Drop me")
    path = tmp_path / "docs" / "architecture-rules.md"
    path.write_text("# Ours\n\nNotes to keep.\n\n- Written by hand\n", encoding="utf-8")
    assert [r["rule"] for r in memory.reflect()] == ["Written by hand"]
    memory.remember("Second")
    assert "Notes to keep." in path.read_text(encoding="utf-8")


# DEV-304 AC-9
def test_scoped_rules_are_mirrored_for_claude_code(tmp_path):
    memory = bank(tmp_path)
    memory.remember("Validate every request body", paths=["src/api/**"])
    [managed] = (tmp_path / ".claude" / "rules").glob("agtoosa-*.md")
    assert 'paths:\n  - "src/api/**"' in managed.read_text(encoding="utf-8")
    own = write(tmp_path, ".claude/rules/mine.md", "- mine\n")
    (tmp_path / "docs" / "architecture-rules.md").write_text("# Rules\n", encoding="utf-8")
    assert memory.sync_claude_rules() == []
    assert not managed.exists() and own.exists()


def promote(root, rule_id, path=None, command=None):
    args = SimpleNamespace(rule_id=rule_id, deny_path=path, deny_command=command)
    return lifecycle_cmd.cmd_review_promote(args, root)


# DEV-304 AC-10 AC-11 AC-12
def test_a_repeated_lesson_can_be_promoted_by_a_person_only(tmp_path, monkeypatch, capsys):
    args = SimpleNamespace(rule="Never edit generated files", domain=None, tags=None, paths=None)
    lifecycle_cmd.cmd_review_remember(args, tmp_path)
    assert "promote" not in capsys.readouterr().out
    lifecycle_cmd.cmd_review_remember(args, tmp_path)
    assert "agtoosa review promote concept:memory:never_edit_generated_files" in capsys.readouterr().out
    rule_id = "concept:memory:never_edit_generated_files"

    monkeypatch.setattr(approvals, "caller_identity", lambda: approvals.AGENT)
    assert promote(tmp_path, rule_id, path="gen/**") == 1
    assert not (tmp_path / policy.POLICY_FILE).exists()

    monkeypatch.setattr(approvals, "caller_identity", lambda: approvals.HUMAN)
    write(tmp_path, ".agtoosa/policy.yml", "# ours\nversion: 1\ncommands:\n  deny: [\"rm -rf *\"]\n")
    assert promote(tmp_path, rule_id, path="gen/**") == 0
    out = capsys.readouterr().out
    assert "Enforced: Claude Code" in out and "Instructed only" in out
    assert promote(tmp_path, rule_id, command="make regen") == 0
    text = (tmp_path / policy.POLICY_FILE).read_text(encoding="utf-8")
    loaded = policy.load(tmp_path)
    assert text.startswith("# ours\n")
    assert loaded.commands_deny == ["rm -rf *", "make regen"] and loaded.path_deny == ["gen/**"]
    assert promote(tmp_path, "nope", path="x") == 1


# DEV-304 AC-11
def test_promoting_without_a_policy_keeps_the_default_denials(tmp_path):
    assert policy.add_denial(tmp_path, "paths", "gen/**")
    assert set(policy.DEFAULT_POLICY["paths"]["deny"]) <= set(policy.load(tmp_path).path_deny)
    assert not policy.add_denial(tmp_path, "paths", "gen/**")


# DEV-304 AC-13
def test_appended_memory_is_dated_and_curation_only_proposes(tmp_path):
    today = datetime.date.today().isoformat()
    agent_memory.write_layer(tmp_path, "dev", "memory", "- seed\n")
    path = agent_memory.write_layer(tmp_path, "dev", "memory", "- new fact\n- old [2020-01-01]\n", append=True)
    agent_memory.write_layer(tmp_path, "dev", "memory", "plain note", append=True)
    text = path.read_text(encoding="utf-8")
    assert f"- new fact [{today}]" in text and "- old [2020-01-01]\n" in text and f"- plain note [{today}]" in text
    agent_memory.write_proposal(tmp_path, "dev")
    assert path.read_text(encoding="utf-8") == text
