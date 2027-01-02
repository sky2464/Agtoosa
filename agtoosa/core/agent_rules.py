"""Universal AI Agent Workflow Enforcement & Instruction Injector (DEV-058).

Ensures all future AI development across Claude Code, Cursor, Antigravity, Copilot,
and Windsurf adheres to AgToosa graph synchronization, boundary reviews, and quality gates.
"""

from pathlib import Path
import re

from agtoosa.core import safe_write
from typing import Any, Dict, List, Optional

RULES_START_TAG = "<!-- AGTOOSA_AGENT_RULES_START -->"
RULES_END_TAG = "<!-- AGTOOSA_AGENT_RULES_END -->"

AGENT_INSTRUCTIONS_BODY = f"""{RULES_START_TAG}
## Architectural Guardrails & Graph-Native Workflow (AgToosa)

This repository is governed by AgToosa architectural knowledge graph and quality gates.
All AI agents working in this workspace must adhere to the following workflow:

1. **Pre-Flight Architecture Discovery**:
   Before modifying existing modules, classes, or dependencies, query the codebase topology and blast radius:
   ```bash
   agtoosa query "<feature_or_symbol>" --budget 1500
   ```

2. **Continuous Graph Synchronization**:
   Whenever you add, modify, or delete files, refresh the local knowledge graph:
   ```bash
   agtoosa graph build
   ```

3. **Architecture Quality Gate & Boundary Verification**:
   Before completing tasks or committing changes, verify architectural invariants (zero cycles, strict layer boundaries):
   ```bash
   agtoosa review
   ```
   Do not commit code if `agtoosa review` reports circular dependencies or unauthorized layer crossing.

4. **Emergency Rollback**:
   If an automated refactoring or migration causes architectural regressions, list the backups and roll back the one it made:
   ```bash
   agtoosa refactor backups
   agtoosa refactor rollback <backup_id>
   ```
5. **Ordinary requests, no slash command needed**:
   When `.agtoosa/autopilot.json` says `auto` or `guided`, check what a request allows before you edit:
   ```bash
   agtoosa skill route "<the person's words>" --json
   ```
   Stay within `intent.effects`: questions, ideas and quoted commands are read-only, and releasing needs a direct
   instruction. Before a full plan or spec, run the interview in the `ag-plan` instructions. In `guided`, say why
   before you act. In `manual` or `off`, or without that file, act only on an Agtoosa command the person types.

{RULES_END_TAG}"""

CURSOR_MDC_HEADER = """---
description: AgToosa Graph-Native Architectural Guardrails
globs: *
---"""

CURSOR_MDC_CONTENT = f"""{CURSOR_MDC_HEADER}
{AGENT_INSTRUCTIONS_BODY}
"""


OLD_RULES_BLOCK = re.compile(r"<!-- AgToosa v\d[\w.]* START -->.*?<!-- AgToosa END -->[ \t]*\n?", re.DOTALL)
RULE_FILES = {"agents": "AGENTS.md", "claude": "CLAUDE.md", "windsurf": ".windsurfrules", "copilot": ".github/copilot-instructions.md"}


def retire_old_rules(path: Path, root: Path, header: str = "") -> bool:
    """Remove the managed rules block an AgToosa v0.x install wrote; text outside the markers is kept. Undoable."""
    if not path.is_file() or path.is_symlink():
        return False
    before = path.read_text(encoding="utf-8", errors="ignore")
    after = OLD_RULES_BLOCK.sub("", before)
    if after == before:
        return False
    safe_write.write(path, safe_write.same_newlines(path, after if after.strip() else f"{header}\n"), label="agent rules", root=root)
    return True


def host_support(target: str) -> Dict[str, Any]:
    """Whether a host reads project instructions. Agtoosa never intercepts prompts; it only instructs the host."""
    rules = {**RULE_FILES, "opencode": RULE_FILES["agents"], "cursor": ".cursor/rules/agtoosa.mdc"}.get(target)
    if rules:
        return {"host": target, "instructions": rules, "plain_requests": True,
                "note": "follows the project instructions; it is guidance to the assistant, not enforcement"}
    return {"host": target, "instructions": None, "plain_requests": False,
            "note": "no project instructions are read; type the Agtoosa command (for example /ag)"}


AGENTS_IMPORT = "@AGENTS.md"
_IMPORTS_AGENTS = re.compile(r"(?<![\w`])@(?:\./|\.\./)?AGENTS\.md(?![\w`])")


def imports_agents(path: Path) -> bool:
    """True when the instruction file reaches the AGENTS.md beside the workspace root."""
    if not path.is_file():
        return False
    if path.is_symlink() and path.resolve().name == "AGENTS.md":
        return True
    text = re.sub(r"```.*?```|`[^`\n]*`", "", path.read_text(encoding="utf-8", errors="ignore"), flags=re.DOTALL)
    return bool(_IMPORTS_AGENTS.search(text))


def _has_rules(path: Path) -> bool:
    return path.is_file() and RULES_START_TAG in path.read_text(encoding="utf-8", errors="ignore")


def install_claude_md(root: Path, header: str, journal: bool = True) -> None:
    """Write the rules for Claude Code without hiding an existing AGENTS.md (DEV-304).

    Claude Code reads only CLAUDE.md when both exist, so a new CLAUDE.md imports AGENTS.md. When the
    import already brings the rules block in, CLAUDE.md is left alone.
    """
    target, agents = root / "CLAUDE.md", root / "AGENTS.md"
    if not target.exists() and agents.is_file():
        body = f"{header}\n\n{AGENTS_IMPORT}\n"
        if not _has_rules(agents):
            body += f"\n{AGENT_INSTRUCTIONS_BODY}\n"
        safe_write.write(target, body, label="agent rules", root=root, journal=journal)
        return
    if imports_agents(target) and _has_rules(agents) and not _has_rules(target):
        return
    AgentWorkflowEnforcer.inject_or_update(target, AGENT_INSTRUCTIONS_BODY, default_header=header, root=root, journal=journal)


class AgentWorkflowEnforcer:
    """Installs and non-destructively manages Agtoosa instructions in agent rule files."""

    def __init__(self, workspace_root: Optional[Path] = None):
        self.workspace_root = (workspace_root or Path.cwd()).resolve()

    def is_enforced(self) -> bool:
        """Return True if at least one primary agent rule file has Agtoosa rules installed."""
        primary_files = [
            self.workspace_root / "AGENTS.md",
            self.workspace_root / "CLAUDE.md",
            self.workspace_root / ".cursor" / "rules" / "agtoosa.mdc",
        ]
        for f in primary_files:
            if f.exists():
                text = f.read_text(encoding="utf-8", errors="ignore")
                if RULES_START_TAG in text:
                    return True
        return False

    def get_status(self) -> Dict[str, Any]:
        """Inspect workspace agent rule files and report enforcement status."""
        targets = {
            "AGENTS.md": self.workspace_root / "AGENTS.md",
            "CLAUDE.md": self.workspace_root / "CLAUDE.md",
            "Cursor (.cursor/rules/agtoosa.mdc)": self.workspace_root / ".cursor" / "rules" / "agtoosa.mdc",
            "Windsurf (.windsurfrules)": self.workspace_root / ".windsurfrules",
            "GitHub Copilot (.github/copilot-instructions.md)": self.workspace_root / ".github" / "copilot-instructions.md",
        }
        report: Dict[str, bool] = {}
        for name, p in targets.items():
            if p.exists():
                text = p.read_text(encoding="utf-8", errors="ignore")
                report[name] = RULES_START_TAG in text
            else:
                report[name] = False
        if imports_agents(targets["CLAUDE.md"]) and _has_rules(targets["AGENTS.md"]):
            report["CLAUDE.md"] = True

        return {
            "is_enforced": any(report.values()),
            "files": report
        }

    @staticmethod
    def inject_or_update(
        file_path: Path,
        rules_block: str,
        default_header: str = "",
        root: Optional[Path] = None,
        journal: bool = True,
    ) -> bool:
        """Inject or non-destructively update delimited rules block in target file."""
        file_path.parent.mkdir(parents=True, exist_ok=True)

        if not file_path.exists():
            initial_content = f"{default_header}\n\n{rules_block}\n" if default_header else f"{rules_block}\n"
            safe_write.write(file_path, initial_content.strip() + "\n", label="agent rules", root=root, journal=journal)
            return True

        content = file_path.read_text(encoding="utf-8", errors="ignore")

        # If existing block found, replace it precisely using exact boundary tags
        start_idx = content.find(RULES_START_TAG)
        end_idx = content.find(RULES_END_TAG)
        if start_idx != -1 and end_idx != -1 and end_idx >= start_idx:
            full_end = end_idx + len(RULES_END_TAG)
            new_content = content[:start_idx] + rules_block + content[full_end:]
            safe_write.write(file_path, safe_write.same_newlines(file_path, new_content), label="agent rules", root=root, journal=journal)
            return True

        # Append to end if not present
        new_content = content.rstrip() + "\n\n" + rules_block + "\n"
        safe_write.write(file_path, safe_write.same_newlines(file_path, new_content), label="agent rules", root=root, journal=journal)
        return True

    def install_all(
        self,
        targets: Optional[List[str]] = None,
        with_git_hooks: bool = False,
    ) -> Dict[str, Any]:
        """Install or update Agtoosa governance instructions across agent targets."""
        target_list = [t.lower() for t in (targets or ["all"])]
        all_targets = "all" in target_list

        installed_files: List[str] = []
        retired = [rel for key, rel in RULE_FILES.items() if (all_targets or key in target_list) and retire_old_rules(
            self.workspace_root / rel, self.workspace_root, f"# Agent Guidelines ({self.workspace_root.name})")]

        # 1. AGENTS.md (Universal standard: Antigravity, Gemini CLI, Codex, Cursor)
        if all_targets or "agents" in target_list:
            p = self.workspace_root / "AGENTS.md"
            header = f"# Repository Guidelines ({self.workspace_root.name})"
            self.inject_or_update(p, AGENT_INSTRUCTIONS_BODY, default_header=header, root=self.workspace_root)
            installed_files.append("AGENTS.md")

        # 2. CLAUDE.md (Claude Code)
        if all_targets or "claude" in target_list:
            header = f"# Claude Guidelines ({self.workspace_root.name})"
            install_claude_md(self.workspace_root, header)
            installed_files.append("CLAUDE.md")

        # 3. Cursor MDC rule
        if all_targets or "cursor" in target_list:
            p = self.workspace_root / ".cursor" / "rules" / "agtoosa.mdc"
            # front matter is the file header and the rules block is the only managed part, so a
            # second run replaces the block instead of nesting a second front matter inside it
            self.inject_or_update(p, AGENT_INSTRUCTIONS_BODY, default_header=CURSOR_MDC_HEADER, root=self.workspace_root)
            installed_files.append(".cursor/rules/agtoosa.mdc")

        # 4. Windsurf rules
        if all_targets or "windsurf" in target_list:
            p = self.workspace_root / ".windsurfrules"
            self.inject_or_update(p, AGENT_INSTRUCTIONS_BODY, root=self.workspace_root)
            installed_files.append(".windsurfrules")

        # 5. GitHub Copilot instructions
        if all_targets or "copilot" in target_list:
            p = self.workspace_root / ".github" / "copilot-instructions.md"
            header = "# GitHub Copilot Instructions"
            self.inject_or_update(p, AGENT_INSTRUCTIONS_BODY, default_header=header, root=self.workspace_root)
            installed_files.append(".github/copilot-instructions.md")

        return {
            "workspace": str(self.workspace_root),
            "installed_files": installed_files,
            "retired_rules": retired,
            "is_enforced": True
        }
