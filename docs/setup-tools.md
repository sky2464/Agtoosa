# Setup tools: skills, user-global install, out-of-repo state, CLI detection

All offline.

- `agtoosa skill install --workflows [-t all|agents|opencode|claude]` writes the `/ag-*`, `/agi-*` and `agtoosa-*` `SKILL.md` files; when the target includes OpenCode it also writes one `.opencode/commands/<name>.md` slash command per workflow. `agtoosa setup|agent-init|autopilot` installs the same skills and slash commands for its target (use `-t opencode` for OpenCode only).
- `agtoosa skills list|show NAME|install NAME...|detect|generate [--dry-run]` — a built-in library of 21 engineering skills (tdd, code-review, debugging, security-review, api-design, python, react, go, docker, terraform...). `detect` finds your stacks from manifests; `generate` installs the base skills plus the ones that match. Files go to `.agtoosa/skills/NAME/SKILL.md` and are journaled (`agtoosa undo`).
- `agtoosa adapters detect` / `adapters install --detected` — only adapters for AI CLIs found on PATH (Claude Code, Codex, Gemini CLI, OpenCode, Cursor, Windsurf, Copilot, Kiro). Kiro writes `.kiro/steering/agtoosa.md`.
- `agtoosa global install|status|uninstall [--home DIR] [--detected] [PLATFORM...]` — writes the managed rules block to user-level files (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`, `~/.config/opencode/AGENTS.md`) so repositories need no files. Uninstall removes only the block. Platforms without a documented user-level file are reported.
- `agtoosa state status|externalize FOLDER|internalize` — keep `.agtoosa` outside the repository (symlink into `FOLDER/<repo hash>`). The folder must be outside the repo and empty for that repo; needs symlink support (on Windows, developer mode).
