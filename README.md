# AgToosa 🚀

![Agtoosa — graph-native engineering intelligence](docs/assets/agtoosa-hero.gif)

**The Intelligent Codebase Map for Developers and AI Agents.**

*Like a live GPS and structural blueprint for your code — know what breaks before you touch a line, slash AI token costs by >70%, and ship verified software with zero guesswork.*

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Storage: SQLite FTS5](https://img.shields.io/badge/storage-SQLite%20FTS5-green.svg)](https://sqlite.org/)
[![Protocol: MCP Ready](https://img.shields.io/badge/protocol-Model%20Context%20Protocol-purple.svg)](https://modelcontextprotocol.io/)
[![Zero Daemons](https://img.shields.io/badge/architecture-100%25%20Local%20%7C%20Zero%20Daemons-success.svg)](https://github.com/sky2464/Agtoosa)

---

## ⚡ Quick Start (60 Seconds)

### 1. Install Agtoosa

**Fastest, no clone (from PyPI, once a release is published):**
```bash
uvx agtoosa init           # run once without installing
uv tool install agtoosa    # or install it
pipx install agtoosa       # or with pipx
python -m pip install agtoosa   # or with pip inside a virtual environment
```
Each [GitHub Release](https://github.com/sky2464/Agtoosa/releases) hosts the wheel and sdist, standalone binaries (no Python needed) for macOS, Linux and Windows, the VS Code/Cursor `.vsix`, SHA-256 checksums and `Formula/agtoosa.rb`. Releases are cut by pushing a `vX.Y.Z` tag; optional PyPI and marketplace setup and the exact asset list are in [docs/releasing.md](docs/releasing.md). Until PyPI publishing is enabled, use the `git+https` commands below or the release assets.

**VS Code / Cursor extension (once a marketplace release is published):**
Install `agtoosa.agtoosa-vscode` from the [VS Code Marketplace](https://marketplace.visualstudio.com/items?itemName=agtoosa.agtoosa-vscode) or [Open VSX](https://open-vsx.org/extension/agtoosa/agtoosa-vscode). Marketplace publishing is owner-gated on `VSCE_PAT` / `OVSX_PAT` secrets; `python scripts/build_extension.py` builds the VSIX locally, and manual `workflow_dispatch` runs upload the VSIX artifact without publishing.

**One-Line Automated Install:**

*macOS & Linux:*
```bash
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash
```

*Windows (PowerShell):*
```powershell
irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | iex
```

**Or Global CLI via Package Manager (Cross-Platform):**
```bash
# Using uv (fastest on macOS, Linux, and Windows):
uv tool install --force git+https://github.com/sky2464/Agtoosa.git

# Or using pipx (always use --force to cleanly overwrite CLI symlinks):
pipx install --force git+https://github.com/sky2464/Agtoosa.git

# Or using standard pip:
# macOS & Linux:
python3 -m pip install --upgrade git+https://github.com/sky2464/Agtoosa.git

# Windows:
py -m pip install --upgrade git+https://github.com/sky2464/Agtoosa.git
```
> 💡 **Tip:** If switching between `uv` and `pipx`, always specify `--force` so the installer overwrites the existing CLI binary without warning.

**Or From Source (for contributors & developers):**
```bash
git clone https://github.com/sky2464/Agtoosa.git
cd Agtoosa

# macOS & Linux:
./install.sh
# (Manual venv: uv venv && source .venv/bin/activate && uv pip install -e '.[full]')

# Windows (PowerShell):
.\install.ps1
# (Manual venv: py -m venv .venv && .venv\Scripts\Activate.ps1 && pip install -e ".[full]")
```

**To Update Agtoosa to Latest at Any Time:**
```bash
# Built-in self update (macOS, Linux, and Windows):
agtoosa update

# Or re-run the universal installer:
# macOS & Linux:
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash

# Windows (PowerShell):
irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | iex
```

---

### 2. Map Any Project

Navigate to **your project directory** (e.g. your Python, TypeScript, Go, or multi-language repo) and index it:

```bash
cd /path/to/your/project      # (or cd C:\path\to\your\project on Windows)

# Turn on Autopilot (agent rules for Claude, Cursor, OpenCode, Copilot and Antigravity,
# git hooks, and the /ag-* workflow skills and OpenCode slash commands)
agtoosa autopilot

# Build the knowledge graph (creates .agtoosa/graph.db locally)
agtoosa graph build

# Launch the interactive visual web studio in your default browser
agtoosa graph view --serve --open
```

> 💡 **Tips:**
> - You can index any project from anywhere with `agtoosa -C /path/to/your/project graph build`.
> - If working inside a virtual environment without activating, prepend `uv run agtoosa ...`.
> - If port 8080 is already occupied by another service, Agtoosa Studio automatically binds to the next available port (e.g. 8081).

---

## 💡 What Agtoosa Does

Agtoosa turns your codebase into a local, queryable **knowledge graph** stored in SQLite (`.agtoosa/graph.db`):

- **100% Local & Zero External Daemons:** No cloud services, no Docker containers, and no code leaves your machine.
- **Instant Blast Radius Prediction:** Predict exactly what functions, API endpoints, and tests will break before making a code change.
- **Surgical AI Context Packs:** Feed AI coding assistants (Claude, Cursor, Copilot) only the precise subgraph they need under a strict token limit, cutting API bills by 70%+.
- **Interactive Visual Studio:** Explore dependencies, architectural clusters, PageRank hubs, and circular dependency warnings in 2D/3D.
- **Verifiable Delivery Gates:** Mathematically trace *User Story → Implementation → Unit Tests → Passing Evidence* before releasing.

---

## 🎬 Everyday Scenarios

### 1. "What breaks if I touch this?" (Blast Radius Analysis)
```bash
agtoosa graph impact AuthService
```
```text
🎯 Blast Radius for symbol 'AuthService' (depth: 3):
   ├── 📁 api/routes/login.py :: handle_login() [CALLS]
   ├── 📁 api/routes/checkout.py :: process_payment() [CALLS]
   ├── 📁 workers/audit.py :: record_user_login() [IMPORTS]
   └── 🧪 tests/test_auth.py :: test_token_refresh() [VERIFIES]
⚠️  Impact Score: 4 files, 12 callers, 2 critical customer endpoints affected.
```

---

### 2. "Give my AI assistant only what it needs" (Stop Wasting Tokens)
Compile a surgical context pack within a strict token budget:
```bash
agtoosa query "PaymentGateway" --budget 1500
```
Agtoosa extracts the exact function signatures, dependency types, and relevant docstrings under 1,500 tokens.

---

### 3. "Clean up zombie code safely" (Dead Code Pruning)
```bash
# Preview dead code with confidence scores and safety explanations
agtoosa refactor dead-code --dry-run --verbose

# Apply pruning with automatic rollback backup
agtoosa refactor dead-code --apply

# Rollback anytime if needed
agtoosa refactor rollback <backup_id>
```

---

### 4. "Is this feature ready to ship?" (Delivery Verification Gate)
```bash
agtoosa ship DEV-001
```
```text
🔍 Verifying Delivery Gate for DEV-001:
   [✓] Spec Defined: User authentication with JWT
   [✓] Code Implemented: agtoosa.auth.jwt_handler (120 LOC)
   [✓] Acceptance Criteria: 3/3 satisfied
   [✓] Test Evidence: tests/test_auth.py (Passed in 0.04s)
==================================================
✅ RELEASE GATE PASSED: DEV-001 is verified and ready to ship!
```

---

### 5. "Did I break architectural rules or introduce cycles?" (Architecture Review)
```bash
agtoosa review
```
```text
🔍 AgToosa Architecture Review Verdict: ✅ [APPROVED]
   • Modified Files Checked: 2
   ✨ Zero architectural drift detected! Layer boundaries and cycles clean.
```
Audit working tree or Git PR branches against layer boundaries, cycles, and blast radius:
```bash
# Review current working tree against a base branch:
agtoosa review --diff main

# Record project architectural rules into persistent memory:
agtoosa review remember "services must never directly query sqlite tables without repository layer"
```

---

## 🤖 Works With Your AI Tools (Native MCP)

Agtoosa runs a native **Model Context Protocol (MCP)** server so AI assistants in **Claude Code, Cursor, Windsurf, Copilot, OpenCode, or Antigravity** can query your codebase map directly.

### Claude Desktop / Claude Code
Add this to your `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "agtoosa": {
      "command": "agtoosa",
      "args": ["mcp"],
      "cwd": "/path/to/your/project"
    }
  }
}
```
> 💡 **Windows Tip:** In `claude_desktop_config.json` on Windows, format `"cwd"` with forward slashes (e.g. `"C:/Users/username/my-project"`) or escaped backslashes (`"C:\\Users\\username\\my-project"`).

**Native Tools Provided to Your AI:**
- `agtoosa_search_graph` — Search symbols and architectural concepts.
- `agtoosa_get_symbol` — Inspect exact callers and callees.
- `agtoosa_query_impact` — Calculate blast radius before modifying code.
- `agtoosa_compile_context` — Retrieve token-budgeted subgraphs.

### Drive the plan → build → ship flow from your AI host
`agtoosa autopilot` (or `agtoosa skill install --workflows`) installs portable `SKILL.md` workflow skills and, for OpenCode, one slash command per workflow in `.opencode/commands/`:

- `/ag` — what is next: check the track and route to plan, build or ship.
- `/ag-plan` — turn a request into an approved spec with acceptance criteria and tasks.
- `/ag-build` — build one task test-first, tick it and run the architecture review.
- `/ag-status` — read-only Master-Plan review: health score, findings with fixes, git activity and the one next step.
- `/ag-ship` — readiness check, then changelog, spec archive, plan update and retro.
- `/ag-handoff` — save local session state in `docs/handoffs/SESSION.md` between sessions.

Plain phrases like "what next", "build the next task" or "ship it" route to the same skills with `agtoosa skill route "<phrase>"`. See [docs/simple-flow.md](docs/simple-flow.md).

---

## 🛠️ Essential Command Cheat Sheet

| Command | What It Does |
|---|---|
| `agtoosa autopilot` | Turn on architecture autopilot: agent rules (Claude, Cursor, OpenCode, Copilot), git hooks, workflow skills and OpenCode slash commands |
| `agtoosa skill install --workflows` | Install the `/ag-*` workflow skills (and OpenCode slash commands in `.opencode/commands/`) |
| `agtoosa status plan` | Score `docs/Master-Plan.md` health and list findings with fixes |
| `agtoosa graph build [--clean]` | Index or re-index the project into local `.agtoosa/graph.db` |
| `agtoosa graph status` | Check graph stats (files, nodes, connections, freshness) |
| `agtoosa graph view --serve --open` | Launch the interactive visual web studio (port 8080 with auto-port fallback) |
| `agtoosa review [--diff main]` | Audit working tree / PR diff for layer violations, cycles, and blast radius |
| `agtoosa review remember "<rule>"` | Store project architectural rules and invariants into codebase memory |
| `agtoosa graph impact <symbol>` | Calculate blast radius and upstream caller chain |
| `agtoosa graph query "<query>"` | Search symbols, types, and concepts with FTS5 lexical ranking |
| `agtoosa query "<target>" --budget 1500` | Compile surgical AI context pack under a token limit |
| `agtoosa graph explain <symbol>` | Deep explanation of an entity, relationships, and source links |
| `agtoosa graph path <Source> <Target>` | Trace connection paths between any two components |
| `agtoosa refactor dead-code` | Detect and prune unused functions and zombie classes |
| `agtoosa ship [STORY_ID]` | Verify release delivery gate (Story → Code → Test evidence) |
| `agtoosa guard --daemon` | Run pre-push drift guard in the background |
| `agtoosa mcp` | Launch native Model Context Protocol server on stdio |
| `agtoosa update` | Self-update Agtoosa to the latest version from GitHub |

---

## 🔬 Under the Hood

```mermaid
flowchart TD
    subgraph Input ["1. Source Code & Specs"]
        SRC["Codebase (.py, .ts, .go, .rs, .java, etc.)"]
        SPECS["Specs & Markdown Docs"]
        TESTS["Test Suites & Results"]
    end

    subgraph Engine ["2. Local Graph Engine"]
        PARSER["Python AST & Polyglot Extractors"]
        SQLITE[("SQLite Database + FTS5")]
        NX["NetworkX Topology Runtime"]
    end

    subgraph Intelligence ["3. Developer & AI Intelligence"]
        BLAST["Blast Radius & Impact Engine"]
        RAG["Context Compiler (Submodular RAG)"]
        STUDIO["Visual Studio (Cytoscape.js)"]
        MCP["Model Context Protocol (MCP)"]
    end

    SRC --> PARSER
    SPECS --> PARSER
    TESTS --> PARSER
    PARSER --> SQLITE
    SQLITE <--> NX
    NX --> BLAST
    NX --> RAG
    NX --> STUDIO
    NX --> MCP
```

- **Zero-Dependency Core:** Python 3.11+ standard library + local transactional SQLite with FTS5 search.
- **Multi-Language Parsing:** Full standard-library AST for Python; dedicated extractors for TypeScript/JavaScript, Go, Rust, Java, Kotlin, C/C++, C#, Shell, SQL DDL, and Dockerfile.
- **Sub-Second Performance:** Incremental hashing skips unchanged files; queries and blast radius resolve in milliseconds.

---

## 📚 Documentation & Specifications

- 🗺️ **[Master Plan](docs/Master-Plan.md):** Complete project roadmap, milestones, and delivery stages.
- 🏛️ **[Master Architecture](docs/Master-Architecture.md):** Formal C4 diagrams, container boundaries, and schemas.
- 📊 **[Capability Matrix](docs/Capability-Matrix.md):** Complete feature parity and reference capabilities.
- 🧭 **[The Simple Flow](docs/simple-flow.md):** The `/ag` plan → build → ship workflow skills and slash commands.
- 🛡️ **[EPIC-001: Trusted Knowledge Intelligence](docs/specs/epic-001-trusted-knowledge-intelligence.md):** Extraction precision and graph truth.
- 🔬 **[EPIC-002: Measured Parity and Complete Knowledge Coverage](docs/specs/epic-002-measured-parity-and-knowledge-coverage.md):** Grammar-backed adapters, gold corpora and paired comparison evidence.
- 📦 **[Releasing](docs/releasing.md):** Tag-based PyPI, binary and marketplace release process.
- 🤝 **[Contributing Guidelines](AGENTS.md):** Code style, module organization, and testing workflows.

---

## 🧬 History

AgToosa is the merge point of several earlier projects:

- **This repository** started as *Agtoosa2*, the graph-native knowledge engine. In December 2026 it took over the AgToosa name and became the main product.
- **AgToosa-legacy** is the original Bash/PowerShell AgToosa generator (last release v0.3.64). Its spec-driven workflow pack (spec, TDD build, review, ship, verifier, platform adapters) is being ported here.
- **AFC (Flight Control)** is being folded in.
- The old `bash <(curl …/AgToosa/main/bootstrap.sh)` one-liner still works and installs the current AgToosa.

New stories are numbered from **DEV-225** on, so they don't collide with either earlier series.

## 📄 License

AgToosa is open-source software licensed under the **[MIT License](LICENSE)**.
