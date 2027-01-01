"""User-global install and AI CLI detection (DEV-216, DEV-224). The home directory is a parameter, never assumed."""

import re
import shutil
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agtoosa.core import agent_rules as ar
from agtoosa.workflow import adapters as ad

BINARIES: Dict[str, List[str]] = {"claude-code": ["claude"], "codex": ["codex"], "gemini-cli": ["gemini"], "opencode": ["opencode"],
                                  "cursor": ["cursor-agent", "cursor"], "windsurf": ["windsurf"], "copilot": ["copilot"], "kiro": ["kiro", "kiro-cli"],
                                  "cline": ["cline"], "roo-code": ["roo"], "aider": ["aider"], "continue": ["cn"],
                                  "zed": ["zed"], "amp": ["amp"], "trae": ["trae"], "codebuddy": ["codebuddy"]}
# platform -> user-level instructions file relative to home; platforms without a documented one are not touched
GLOBAL_FILES: Dict[str, str] = {"claude-code": ".claude/CLAUDE.md", "codex": ".codex/AGENTS.md", "gemini-cli": ".gemini/GEMINI.md",
                                "opencode": ".config/opencode/AGENTS.md",
                                # DEV-323: documented user-level rule files. Aider, Zed and Trae have none; use --project.
                                "cline": "Documents/Cline/Rules/agtoosa.md", "roo-code": ".roo/rules/agtoosa.md",
                                "continue": ".continue/rules/agtoosa.md", "amp": ".config/amp/AGENTS.md",
                                "codebuddy": ".codebuddy/CODEBUDDY.md"}
BLOCK = re.compile(re.escape(ar.RULES_START_TAG) + r"[\s\S]*?" + re.escape(ar.RULES_END_TAG) + r"\n?")


def detect(which: Callable[[str], Optional[str]] = shutil.which) -> List[str]:
    return sorted(pid for pid, names in BINARIES.items() if pid in ad.PLATFORMS and any(which(n) for n in names))


def install(home: Path, platforms: List[str]) -> Dict[str, List[str]]:
    done, skipped = [], []
    for pid in platforms:
        if pid not in ad.PLATFORMS:
            raise ad.AdapterError(f"unknown platform '{pid}'")
        rel = GLOBAL_FILES.get(pid)
        if rel is None:
            skipped.append(pid)
            continue
        ar.AgentWorkflowEnforcer.inject_or_update(home / rel, ar.AGENT_INSTRUCTIONS_BODY, default_header=ad.PLATFORMS[pid]["header"], root=home, journal=False)
        done.append(rel)
    return {"installed": sorted(set(done)), "no_global_file": skipped}


def status(home: Path) -> Dict[str, Any]:
    out = {}
    for pid, rel in GLOBAL_FILES.items():
        f = home / rel
        out[pid] = {"file": rel, "installed": f.is_file() and ar.RULES_START_TAG in f.read_text(encoding="utf-8", errors="replace")}
    return out


def managed_files(home: Path) -> List[str]:
    """Home-relative files that hold an AgToosa block, the ones ``uninstall`` would edit. Reads only (DEV-407)."""
    found = []
    for rel in sorted(set(GLOBAL_FILES.values())):
        f = home / rel
        if f.is_file() and BLOCK.search(f.read_text(encoding="utf-8", errors="replace")):
            found.append(rel)
    return found


def uninstall(home: Path) -> List[str]:
    """Remove only the managed block, keeping the user's own text."""
    removed = []
    for rel in sorted(set(GLOBAL_FILES.values())):
        f = home / rel
        if f.is_file():
            text = f.read_text(encoding="utf-8")
            new = BLOCK.sub("", text)
            if new != text:
                f.write_text(new, encoding="utf-8")
                removed.append(rel)
    return removed


def install_project(root: Path, platforms: List[str]) -> Dict[str, Any]:
    """Project-scoped install (DEV-323 ``--project``): repo files plus the ``git add`` hint."""
    written = ad.install(root, platforms or None)
    return {"installed": written, "git_add_hint": "git add " + " ".join(sorted(written)) if written else ""}
