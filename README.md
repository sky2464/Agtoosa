# Agtoosa

**Help your AI coding assistant understand your project, so it builds the right thing without breaking the rest.**

[![CI](https://github.com/sky2464/Agtoosa/actions/workflows/pytest.yml/badge.svg)](https://github.com/sky2464/Agtoosa/actions/workflows/pytest.yml)
[![Release](https://img.shields.io/github/v/release/sky2464/Agtoosa)](https://github.com/sky2464/Agtoosa/releases)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png">
  <img alt="Agtoosa: know what a change breaks before you make it" src="docs/assets/hero-light.png">
</picture>

Agtoosa reads your project, keeps a private map of how everything connects, and gives your AI assistant only the part it needs. It runs on your computer. No account, no cloud, and no code leaves your machine.

## Pick your path

<img alt="Three paths: a new AI project, a project you are already building, and keeping Agtoosa updated" src="docs/assets/banner-start.png" width="100%">

### 1. New AI project: start from nothing

**Step 1.** Make an empty folder and open a terminal in it.

```bash
mkdir my-app && cd my-app && git init
```

**Step 2.** Install Agtoosa and set up the folder with one line.

macOS and Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --onboard
```

Windows (PowerShell):

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Onboard
```

**Step 3.** Open your AI coding tool (Claude Code, Cursor, OpenCode and others work) in that folder and say what you want:

```text
/ag-plan a simple to-do list website
```

**Step 4.** Approve the plan, then type `/ag-build`. When it is done, type `/ag-ship`.

### 2. A project you are already building

**Step 1.** Open a terminal inside your project.

```bash
cd path/to/your/project
```

**Step 2.** Run the same one-line install as above. It keeps your files and edits.

**Step 3.** See your project as a map in the browser:

```bash
agtoosa graph view --serve --open
```

**Step 4.** Before you change something, ask what it would break:

```bash
agtoosa graph impact <name-of-a-function-or-file>
```

Not sure what to do next? Type `/ag` in your AI tool and it names the one next step.

### 3. Keep Agtoosa updated

```bash
agtoosa update
```

That fetches the latest version. Then, inside each project, run `agtoosa onboard` again to refresh its rules and skills. It is safe to re-run and keeps your files. Check the version with `agtoosa version`, and see what is new in the [changelog](CHANGELOG.md) or the [latest release](https://github.com/sky2464/Agtoosa/releases/latest).

Something not working? Run `agtoosa doctor`. It lists what is wrong and how to fix it.

## What you get

<img alt="Four ideas: knowledge graph, spec-driven work, automated project management and a coding optimizer" src="docs/assets/banner-pillars.png" width="100%">

[![Agtoosa explainer: knowledge graph, spec-driven work, automated project management and a coding optimizer](docs/assets/agtoosa-explainer.gif)](docs/assets/agtoosa-explainer.mp4)

*A 40-second tour, built with [Remotion](https://www.remotion.dev) ([source](video/README.md)).*

## Four commands for everyday work

<img alt="Four commands: /ag, /ag-plan, /ag-build and /ag-ship" src="docs/assets/banner-flow.png" width="100%">

Type them in your AI tool. `/ag` looks at the project and tells you the next step. `/ag-plan` turns an idea into a plan you approve. `/ag-build` builds it one small task at a time and checks each one. `/ag-ship` checks it is really done and releases it. More in [the simple flow](docs/simple-flow.md).

---

## For power users

Everything below is optional. You do not need any of it to get started.

<details>
<summary><b>Other ways to install</b></summary>

To install the command-line tool only, then set up a repo yourself with `agtoosa onboard`:

```bash
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash
```

```powershell
irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | iex
```

The installers prefer `uv`, then `pipx`, then an isolated `~/.agtoosa/venv`, so nothing is installed into your system Python. You can also install from source with `uv tool install git+https://github.com/sky2464/Agtoosa.git` or `pipx install git+https://github.com/sky2464/Agtoosa.git`, or download a standalone binary (macOS, Linux, Windows) or the wheel from the [latest release](https://github.com/sky2464/Agtoosa/releases/latest).

`agtoosa onboard` creates the missing project context files, installs agent rules, `/ag-*` workflow skills and git hooks, registers the Agtoosa MCP server in `.mcp.json`, and builds `.agtoosa/graph.db`. Pass `--no-git-hooks`, `--no-mcp` or `--no-graph` to skip a step, or `-t opencode` / `claude` / `cursor` to target one agent environment.

</details>

<details>
<summary><b>Common commands</b></summary>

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
| Check the project context and setup | `agtoosa status readiness` |
| Graph health and freshness | `agtoosa graph status` |

Index a project from anywhere with `agtoosa -C /path/to/project graph build`.

</details>

<details>
<summary><b>Use with AI assistants (MCP)</b></summary>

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

`agtoosa autopilot` (or `agtoosa skill install --workflows`) installs the `/ag`, `/ag-plan`, `/ag-build`, `/ag-status`, `/ag-ship` and `/ag-handoff` workflow skills. OpenCode also gets one slash command per workflow in `.opencode/commands/`.

</details>

<details>
<summary><b>Scan a repository you do not own</b></summary>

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

</details>

<details>
<summary><b>Architecture gate in CI</b></summary>

```bash
agtoosa graph build
agtoosa review --strict
```

A reusable GitHub Action is defined in [`action.yml`](action.yml). A VS Code and Cursor extension lives in [`extension/`](extension/README.md).

</details>

<details>
<summary><b>How it works and what is measured</b></summary>

```mermaid
flowchart LR
    SRC["Source, specs, tests"] --> P["Parsers"]
    P --> DB[("SQLite + FTS5 graph")]
    DB --> I["Impact and review"]
    DB --> C["Context compiler"]
    DB --> S["Studio"]
    DB --> M["MCP server"]
```

Python is parsed with the standard-library AST. TypeScript, JavaScript, Go, Rust, Java, Kotlin, C/C++, C#, Shell, SQL and Dockerfile use dedicated extractors. Unchanged files are skipped by content hash, so re-indexing is incremental. Local and dependency-free: Python standard library plus SQLite (FTS5).

- **Token-budgeted context.** Compile the smallest relevant subgraph for an AI assistant under a hard token limit. Measured on the pinned offline task set (simulated reading policy, 43 files): 2.3% fewer tokens [claim:context-token-savings-pct] and 9.3% fewer tool calls [claim:context-tool-call-savings-pct] than raw file reading, with the same task success. Reproduce with `agtoosa benchmark context --check-claims`; details in [docs/context-benchmark.md](docs/context-benchmark.md).

</details>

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
