# Agtoosa

**A graph-native engineering OS.** Agtoosa indexes your codebase into a local SQLite graph, so you and your AI agents can see what a change will break, pull only the context that matters, and enforce architecture rules in CI.

[![CI](https://github.com/sky2464/Agtoosa/actions/workflows/pytest.yml/badge.svg)](https://github.com/sky2464/Agtoosa/actions/workflows/pytest.yml)
[![Release](https://img.shields.io/github/v/release/sky2464/Agtoosa)](https://github.com/sky2464/Agtoosa/releases)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png">
  <img alt="Agtoosa: know what a change breaks before you make it" src="docs/assets/hero-light.png">
</picture>

## See it in 40 seconds

[![Agtoosa explainer: knowledge graph, spec-driven work, automated project management and a coding optimizer](docs/assets/agtoosa-explainer.gif)](docs/assets/agtoosa-explainer.mp4)

| | What it does |
|---|---|
| **Knowledge graph** | Maps how your code connects, so you see what a change will break first. |
| **Spec-driven** | Every task starts as a plan with checks, and tests prove it is done. |
| **Automated project management** | Agents plan, build and review in order. You approve what ships. |
| **Coding optimizer** | Gives your AI agent a small, exact slice of the project instead of all of it. |

The video is built with [Remotion](https://www.remotion.dev); its source is in [`video/`](video/README.md).

## Highlights

- **Local and dependency-free.** Python standard library plus SQLite (FTS5). No daemons, no cloud, no code leaves your machine.
- **Blast radius.** See the callers, endpoints and tests affected before you edit a symbol.
- **Token-budgeted context.** Compile the smallest relevant subgraph for an AI assistant under a hard token limit. Measured on the pinned offline task set (simulated reading policy, 43 files): 2.3% fewer tokens [claim:context-token-savings-pct] and 9.3% fewer tool calls [claim:context-tool-call-savings-pct] than raw file reading, with the same task success. Reproduce with `agtoosa benchmark context --check-claims`; details in [docs/context-benchmark.md](docs/context-benchmark.md).
- **Architecture gate.** Detect dependency cycles and layer violations from the CLI, a git hook or CI.
- **MCP server.** Claude Code, Cursor, Windsurf, Copilot and OpenCode query the graph directly.
- **Studio.** An interactive web UI for dependencies, clusters, hubs and drift.
- **Delivery gate.** Trace each story from spec to code to passing tests before you ship.

## Install

One line installs Agtoosa **and** sets up the repo you are in. Run this from inside your repo (`cd /path/to/your/repo` first).

macOS and Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --onboard
```

Windows (PowerShell):

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Onboard
```

To install the CLI only, then set up any repo yourself with `agtoosa onboard`:

```bash
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash
```

```powershell
irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | iex
```

The installers prefer `uv`, then `pipx`, then an isolated `~/.agtoosa/venv`, so nothing is installed into your system Python. You can also install from source with `uv tool install git+https://github.com/sky2464/Agtoosa.git` or `pipx install git+https://github.com/sky2464/Agtoosa.git`, or download a standalone binary (macOS, Linux, Windows) or the wheel from the [latest release](https://github.com/sky2464/Agtoosa/releases/latest). Update with `agtoosa update`.

## Set up a new repo

The one-liners above already run `agtoosa onboard` for you. To re-run setup or set up another repo later:

```bash
cd /path/to/your/repo
agtoosa onboard
```

`agtoosa onboard` creates the missing project context files, installs agent rules, `/ag-*` workflow skills and git hooks, registers the Agtoosa MCP server in `.mcp.json`, and builds `.agtoosa/graph.db`. It is safe to re-run: existing files, your edits and other MCP servers are kept. Pass `--no-git-hooks`, `--no-mcp` or `--no-graph` to skip a step, or `-t opencode` / `claude` / `cursor` to target one agent environment.

### Scan a repository you do not own

```bash
agtoosa scan ~/code/client-repo          # or an https git URL, with --ref for a branch or tag
agtoosa scan <target> --serve            # read-only Studio on the scan graph
agtoosa mcp --scan <id>                  # read-only MCP over a scan
agtoosa scan <target> --baseline <id>    # new and resolved cycles, hotspots, coverage since an earlier scan
agtoosa scan fleet fleet.yml             # many repos, per-repo limits, one federated graph with cross-repo calls
agtoosa scan rescan fleet.yml            # scheduled rescan: breaker, per-repo diff, digest; read-only unless file_issues is set
agtoosa scan report <id> --format html   # shareable static report
```

`agtoosa scan` never writes into the target. The graph and a cited report (languages and coverage, frameworks, entrypoints, cycles, hotspots, dead-code candidates, test gaps, a suggested spec backlog) go to `~/.agtoosa/scans/<id>/`. `--adopt` runs `onboard` on a local path, only when you ask.

## Quick start

```bash
agtoosa graph view --serve --open  # open Studio (port 8080, falls back if busy)
agtoosa status readiness           # check the project context and setup
agtoosa review                     # check architecture rules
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

`agtoosa onboard` adds the server to `.mcp.json` in your repo:

```json
{
  "mcpServers": {
    "agtoosa": {
      "command": "agtoosa",
      "args": ["mcp"]
    }
  }
}
```

For an assistant that reads a different config file, copy the same entry into its MCP settings. Tools exposed: `agtoosa_search_graph`, `agtoosa_get_symbol`, `agtoosa_query_impact`, `agtoosa_compile_context`.

### Workflow skills and slash commands

`agtoosa autopilot` (or `agtoosa skill install --workflows`) installs the `/ag`, `/ag-next`, `/ag-plan`, `/ag-build`, `/ag-status`, `/ag-ship` and `/ag-handoff` workflow skills (`/ag-next`, which reviews the Master-Plan and routes the next step to `/ag-plan`, `/ag-build` or `/ag-ship`, also answers to `/Next`, `Naxt`, `ag-Next` and `Agtoosa Next`). OpenCode also gets one slash command per workflow in `.opencode/commands/`. See [docs/simple-flow.md](docs/simple-flow.md).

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
