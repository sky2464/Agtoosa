# Agtoosa for power users

Everything beyond the [getting started steps](../README.md): all commands, setup options, scanning, MCP, CI and internals.

## Highlights

- **Local and dependency-free.** Python standard library plus SQLite (FTS5). No daemons, no cloud, no code leaves your machine.
- **Blast radius.** See the callers, endpoints and tests affected before you edit a symbol.
- **Token-budgeted context.** Compile the smallest relevant subgraph for an AI assistant under a hard token limit. Measured on the pinned offline task set (simulated reading policy, 43 files): 2.3% fewer tokens [claim:context-token-savings-pct] and 9.3% fewer tool calls [claim:context-tool-call-savings-pct] than raw file reading, with the same task success. Reproduce with `agtoosa benchmark context --check-claims`; details in [docs/context-benchmark.md](context-benchmark.md).
- **Architecture gate.** Detect dependency cycles and layer violations from the CLI, a git hook or CI.
- **MCP server.** Claude Code, Cursor, Windsurf, Copilot and OpenCode query the graph directly.
- **Studio.** A web page with the next step, specs, plan and agent runs, and a code graph with dependencies, risk and blast radius.
- **Delivery gate.** Trace each story from spec to code to passing tests before you ship.

## Setup options

The one-liners above already run `agtoosa onboard` for you. To re-run setup or set up another repo later:

```bash
cd /path/to/your/repo
agtoosa onboard
```

`agtoosa onboard` creates the missing project context files, installs agent rules, five slash commands and git hooks (it asks before adding any that can block you), registers the Agtoosa MCP server in `.mcp.json`, and builds `.agtoosa/graph.db`. It is safe to re-run: existing files, your edits and other MCP servers are kept. Pass `--no-git-hooks`, `--no-mcp` or `--no-graph` to skip a step, or `-t opencode` / `claude` / `cursor` to target one agent environment.

**Versions.** Onboarding asks which version comes first and which test stages you use, and saves the numbering rule in `docs/constitution.md`. Every new spec then joins a planned version. See [release planning](release-planning.md).

**Git hooks.** `pre-commit` (`agtoosa review --strict`) can block a commit and `pre-push` (`agtoosa guard --strict`) can block a push. `post-merge` and `post-checkout` only refresh the graph. Hooks live in `.git/hooks`, so they apply to every worktree of the repository. A hook you already had is left as it is. Setup asks before it adds the two that can block; without an answer, as in a script, it leaves them out. `--git-hooks` adds them without asking, `--no-git-hooks` adds no hooks at all, and `agtoosa guard --install-hooks` adds them later. To remove only the hooks, run `agtoosa guard --uninstall-hooks`.

**Take it back out.** `agtoosa offboard` lists everything setup added to the project: rules blocks, skills, slash commands, the Claude Code guard, the `.mcp.json` entry, git hooks, project documents nobody changed, and `.agtoosa/`. It removes them only after you say yes, and first copies them to `~/.agtoosa/removed/`. Your own text, specs and settings stay. See [setup tools](setup-tools.md).

**Placeholders.** Onboarding writes `[TODO: ...]` where it does not know an answer, in `docs/context/` and `docs/Master-Plan.md`. The report lists those files, and `agtoosa status readiness` stays "Not ready" until the context files are filled in.

## What the hook guard lets an agent write

The Claude Code hook that `agtoosa onboard` installs denies `Write` and `Edit` outside the repository (`path_outside_workspace`). Two folders Claude Code uses for itself are the exception:

| Folder | Path |
|---|---|
| Memory notes for this repository | `~/.claude/projects/<project>/memory/` (`CLAUDE_CONFIG_DIR` replaces `~/.claude`) |
| Session scratch files | `<temp>/claude-<uid>/<project>/<session>/scratchpad/` |

`<project>` is the path with every non-alphanumeric character replaced by `-`. Git worktrees share the main checkout's memory folder. Sensitive file names, secret content and `paths.deny` rules still apply there. Symlinks and `..` cannot lead out of either folder, and other projects' memory and `~/.claude` settings stay denied. A memory folder moved with `autoMemoryDirectory` or `CLAUDE_CODE_PROJECT_DIR_NAME`, or a project name Claude Code shortens because the path is very long, is not recognised and stays denied.

**Shell commands are not path-checked.** The guard reads the path of file tools only, so a shell redirect such as `echo note > ~/elsewhere` still writes outside the repository. It is a guard rail, not a sandbox.

## Scan a repository you do not own

```bash
agtoosa scan ~/code/client-repo          # or an https git URL, with --ref for a branch or tag
agtoosa scan <target> --serve            # read-only Studio on the scan graph
agtoosa mcp --scan <id>                  # read-only MCP over a scan
agtoosa scan <target> --baseline <id>    # new and resolved cycles, hotspots, coverage since an earlier scan
agtoosa scan fleet fleet.yml             # many repos, per-repo limits, one federated graph with cross-repo calls
agtoosa scan rescan fleet.yml            # scheduled rescan: breaker, per-repo diff, digest; read-only unless file_issues is set
agtoosa scan report <id> --format html   # shareable static report
```

`agtoosa scan` never writes into the target. The graph and a cited report (languages and coverage, frameworks, entrypoints, cycles, hotspots, dead-code candidates, test gaps, a suggested spec backlog) go to `~/.agtoosa/scans/<id>/`. `--adopt` runs `onboard` on a local path, only when you ask. Turn a suggestion into a spec with `agtoosa spec new --from-scan <scan id> --item SCAN-001`.

## Everyday commands

```bash
agtoosa graph view --serve --open  # open Studio (port 8080, falls back if busy)
agtoosa status readiness           # check the project context and setup
agtoosa review                     # check architecture rules
```

Index a project from anywhere with `agtoosa -C /path/to/project graph build`.

A terminal shows the current step, how far it is and, once the pace is measured, the time left in that step. In CI, a pipe or an agent, a build longer than 10 seconds adds one plain line to stderr every 10 seconds; stdout holds only the result.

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
| Finish a task: review, test, tick and commit | `agtoosa build <STORY_ID> --done --test "<command>"` |
| Verify a story is ready to ship | `agtoosa ship <STORY_ID>` |
| See failed checks and unfinished releases | `agtoosa ship follow-up` |
| Score the Master-Plan | `agtoosa status plan` |
| Graph health and freshness | `agtoosa graph status` |
| Check the install and setup | `agtoosa doctor` |
| See which version each story ships in | `agtoosa release` |
| Find parts of a story that can be built together | `agtoosa plan check-parallel <STORY_ID>` |
| Hand a story to another agent and check what comes back | `agtoosa capsule pack <STORY_ID>` |

## Build in parallel and hand work over

A spec can split its work into packages that own different files. `agtoosa plan check-parallel` shows which can run together, `agtoosa lane create` opens one git worktree for each, and `agtoosa lane merge` checks every one before your branch moves. See [delivery tools](delivery.md#work-packages-and-lanes-dev-236).

- **Another agent:** `agtoosa capsule pack|return|verify` packs a story, then refuses a result that touched files outside it, lacks evidence or failed its checks. `agtoosa proof verify <STORY_ID>` finds evidence whose files changed. See [proof commands](proof-commands.md).
- **Unattended runs:** `agtoosa queue` runs saved commands, pauses at a usage limit and continues when you run it again. See [operations](operations.md#queue).
- **Several open stories:** `agtoosa merge-driver install` lets git merge `CHANGELOG.md`, `docs/Master-Plan.md` and `docs/plan/plan.json` story by story. Run it once in each clone. See [merging parallel stories](merge-driver.md).

## Remove dead code

```bash
agtoosa refactor dead-code --dry-run                     # show what would go
agtoosa refactor dead-code --apply --test "pytest -q"    # delete it and check with your tests
```

Both rescan first if the code changed. `--apply` deletes all high-confidence dead Python code (add `--min-confidence medium` for more). A symbol that a library, a template or a run-time name may use is kept and listed as "Needs Review", and so is code in other languages. Your tests run before and after; if they fail after, only the symbols they need are put back. Save the command as `test_command` in `.agtoosa/dispatch.json` to use it every time, also from Studio. To remove one symbol, add `--only path/to/file.py:name` (and `:line` when the file has two of that name). Undo with `agtoosa refactor rollback <backup id>`, which restores whole files as they were before the prune.

## Architecture rules

```bash
agtoosa review remember "Validate every request body" --paths "src/api/**"
agtoosa review reflect
agtoosa review promote <rule-id> --deny-path "gen/**"        # or --deny-command "<pattern>"
```

Rules are kept in `docs/architecture-rules.md`; commit it. You can edit or delete bullets there. Rules recorded
before this file existed are copied into it the first time they are read. A rule with `--paths` reaches a context
pack only when a file in the pack matches (`*` stays in one folder, `**` crosses folders), and is mirrored to
`.claude/rules/agtoosa-*.md` for Claude Code. After editing the file by hand, `agtoosa review reflect` refreshes
that mirror.

Recording the same rule twice suggests `promote`, which adds a denied path or command to `.agtoosa/policy.yml`.
Only a person at an interactive terminal can run it. The check is enforced on Claude Code with the guard hook;
other hosts are only instructed. Comments below the top of the policy file are not kept when it is rewritten.

Setup never hides an existing `AGENTS.md`: a new `CLAUDE.md` imports it with `@AGENTS.md`.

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

For an assistant that reads a different config file, copy the same entry into its MCP settings. Eight tools are listed by default: `agtoosa_ask_project`, `agtoosa_search_graph`, `agtoosa_get_symbol`, `agtoosa_query_impact`, `agtoosa_get_task_context`, `agtoosa_investigate`, `agtoosa_next_work_order`, `agtoosa_verify_ship`. `agtoosa mcp --all-tools` lists the rest.

### Workflow skills and slash commands

`agtoosa onboard` installs five everyday slash commands: `/ag`, `/ag-plan`, `/ag-build`, `/ag-ship` and `/ag-status`. `agtoosa skill install --workflows --advanced` adds six for power users, and `agtoosa skill remove --advanced` takes them out. See [the simple flow](simple-flow.md).

## Architecture gate in CI

```bash
agtoosa graph build
agtoosa review --strict
```

`agtoosa ci review --base-ref origin/main` reviews every file your branch changed since it left the base branch, together with uncommitted files. If the base branch or the shared history is missing, as in a default CI checkout, it is downloaded from the repository's own remote, on your computer too. The download never asks for a login and stops after 120 seconds. If that fails, the report says "Not checked" and why; the build passes with a warning, and fails with `--strict`. Code that many others use is listed and never fails the check. To be warned about it, or blocked with `--strict`, set a limit: `agtoosa guard --max-blast-radius 20`. The pull request bot and `agtoosa guard --base-ref` follow the same rules.

**Performance.** `agtoosa ci benchmark --base origin/main --threshold 10.0 --strict` fails on a slowdown above the threshold, a failed measurement, or a base revision it cannot verify. When none of the changed code can be timed and compared, it passes with the verdict NOT MEASURED, which does not rule out a slowdown. A target over the threshold is measured four more times against the base and counts as slower only when every round agrees, so timing noise in very short functions does not fail a pull request. Unsupported targets are listed separately. When no measurable Python source changed, as in a pull request that only edits documents or tests, it passes and says nothing was timed. `--save-baseline` stores valid timings only.

**A second model's opinion.** `agtoosa review --cross-model` prints a review prompt for your change, with known secrets redacted. Add `--diff origin/main` for committed work and `--story DEV-n` for its criteria. Agtoosa sends nothing: you choose the model, then record its reply with `--result FILE`. The reply is kept as untrusted text and never changes the gate.

**Before a public launch.** `agtoosa ship all --readiness` checks the README and its links, license, security contact, changelog, version numbers and committed secret files. More guides: [metrics](guides/metrics-kit.md), [network use](guides/network-matrix.md), [assistant conformance](guides/behavioral-conformance.md), [case studies](guides/case-study-template.md) and [trust for teams](guides/team-trust-roadmap.md).

A reusable GitHub Action is defined in [`action.yml`](../action.yml). It works in any repository, whatever its language. Copy this workflow into `.github/workflows/agtoosa.yml`:

```yaml
name: Agtoosa

on:
  pull_request:

permissions:
  contents: read
  pull-requests: write
  issues: write

jobs:
  architecture:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: sky2464/Agtoosa@v0.0.6
        with:
          base-ref: origin/${{ github.base_ref }}
```

You can pin a commit hash instead of the tag, so a moved tag never changes the code that runs.

A VS Code and Cursor extension lives in [`extension/`](../extension/README.md).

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

Python is parsed with the standard-library AST and Prisma with its own parser. TypeScript, JavaScript, Go, Rust, Java, Kotlin, C/C++, C#, Ruby, Shell, SQL and Dockerfile work out of the box with simpler pattern matching, and more accurately with the optional `grammars` extra. Swift, PHP and Scala need that extra. `agtoosa graph capabilities` shows what your install uses; limits are in [knowledge coverage](knowledge-coverage.md). Unchanged files are skipped by content hash, so re-indexing is incremental.
