# Agtoosa

**A graph-native engineering OS.** Agtoosa indexes your codebase into a local SQLite graph, so you and your AI agents can see what a change will break, pull only the context that matters, and enforce architecture rules in CI.

[![CI](https://github.com/sky2464/Agtoosa/actions/workflows/pytest.yml/badge.svg)](https://github.com/sky2464/Agtoosa/actions/workflows/pytest.yml)
[![Release](https://img.shields.io/github/v/release/sky2464/Agtoosa)](https://github.com/sky2464/Agtoosa/releases)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

![Agtoosa Studio](docs/assets/agtoosa-hero.gif)

## Highlights

- **Local and dependency-free.** Python standard library plus SQLite (FTS5). No daemons, no cloud, no code leaves your machine.
- **Blast radius.** See the callers, endpoints and tests affected before you edit a symbol.
- **Token-budgeted context.** Compile the smallest relevant subgraph for an AI assistant under a hard token limit.
- **Architecture gate.** Detect dependency cycles and layer violations from the CLI, a git hook or CI.
- **MCP server.** Claude Code, Cursor, Windsurf, Copilot and OpenCode query the graph directly.
- **Studio.** An interactive web UI for dependencies, clusters, hubs and drift.
- **Delivery gate.** Trace each story from spec to code to passing tests before you ship.

## Install

Download a standalone binary (macOS, Linux, Windows) or the wheel from the [latest release](https://github.com/sky2464/Agtoosa/releases/latest), or install from source:

```bash
uv tool install git+https://github.com/sky2464/Agtoosa.git
# or
pipx install git+https://github.com/sky2464/Agtoosa.git
```

Installer scripts: `install.sh` (macOS and Linux) and `install.ps1` (Windows). Update with `agtoosa update`.

## Quick start

```bash
cd /path/to/your/project
agtoosa graph build                # index into .agtoosa/graph.db
agtoosa graph view --serve --open  # open Studio (port 8080, falls back if busy)
agtoosa autopilot                  # optional: agent rules, workflow skills and git hooks
```

Index a project from anywhere with `agtoosa -C /path/to/project graph build`.

## Common tasks

| Goal | Command |
|---|---|
| What breaks if I change this? | `agtoosa graph impact <symbol>` |
| Context for an AI assistant | `agtoosa query "<target>" --budget 1500` |
| Explain a symbol | `agtoosa graph explain <symbol>` |
| Trace a path between two components | `agtoosa graph path <source> <target>` |
| Search symbols and concepts | `agtoosa graph query "<text>"` |
| Check architecture rules | `agtoosa review [--diff main] [--strict]` |
| Store an architecture rule | `agtoosa review remember "<rule>"` |
| Find and remove dead code | `agtoosa refactor dead-code --dry-run` |
| Verify a story is ready to ship | `agtoosa ship <STORY_ID>` |
| Score the Master-Plan | `agtoosa status plan` |
| Graph health and freshness | `agtoosa graph status` |

## Use with AI assistants (MCP)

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

Tools exposed: `agtoosa_search_graph`, `agtoosa_get_symbol`, `agtoosa_query_impact`, `agtoosa_compile_context`.

### Workflow skills and slash commands

`agtoosa autopilot` (or `agtoosa skill install --workflows`) installs the `/ag`, `/ag-plan`, `/ag-build`, `/ag-status`, `/ag-ship` and `/ag-handoff` workflow skills. OpenCode also gets one slash command per workflow in `.opencode/commands/`. See [docs/simple-flow.md](docs/simple-flow.md).

## Architecture gate in CI

```bash
agtoosa graph build
agtoosa review --strict
```

A reusable GitHub Action is defined in [`action.yml`](action.yml). A VS Code and Cursor extension lives in [`extension/`](extension/README.md).

## How it works

```mermaid
flowchart LR
    SRC["Source, specs, tests"] --> P["Parsers"]
    P --> DB[("SQLite + FTS5 graph")]
    DB --> I["Impact and review"]
    DB --> C["Context compiler"]
    DB --> S["Studio"]
    DB --> M["MCP server"]
```

Python is parsed with the standard-library AST. TypeScript, JavaScript, Go, Rust, Java, Kotlin, C/C++, C#, Shell, SQL and Dockerfile use dedicated extractors. Unchanged files are skipped by content hash, so re-indexing is incremental.

## Documentation

- [Master Plan](docs/Master-Plan.md): roadmap and delivery stages
- [The Simple Flow](docs/simple-flow.md): `/ag` plan, build, ship workflow skills
- [Master Architecture](docs/Master-Architecture.md): C4 diagrams and schemas
- [Capability Matrix](docs/Capability-Matrix.md): supported features
- [Releasing](docs/releasing.md): how releases are built
- [Changelog](CHANGELOG.md)

## Contributing

```bash
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest
agtoosa graph build && agtoosa review --strict
```

Read [AGENTS.md](AGENTS.md) for code style, module layout and the PR process.

## License

[MIT](LICENSE)
