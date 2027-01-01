# Agtoosa

[فارسی](docs/i18n/README.fa.md) · [中文](docs/i18n/README.zh.md) · [Español](docs/i18n/README.es.md) · [Deutsch](docs/i18n/README.de.md) · [日本語](docs/i18n/README.ja.md)

### Your AI writes code. Agtoosa makes sure it knows your project first.

Agtoosa gives your AI coding assistant a **map of your project** and a simple **plan, build, ship** routine. Indexing runs locally. External AI providers are optional and require explicit configuration.

[![CI](https://github.com/sky2464/Agtoosa/actions/workflows/pytest.yml/badge.svg)](https://github.com/sky2464/Agtoosa/actions/workflows/pytest.yml)
[![Release](https://img.shields.io/github/v/release/sky2464/Agtoosa)](https://github.com/sky2464/Agtoosa/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png">
  <img alt="Agtoosa: know what a change breaks before you make it" src="docs/assets/hero-light.png">
</picture>

---

## 🚀 Pick your path

<img alt="Three paths: 1, start a new AI project. 2, add Agtoosa to an existing project. 3, keep Agtoosa updated." src="docs/assets/readme-paths.png">

**Before you start:** you need [Python 3.11 or newer](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads).

## ✨ 1. New AI project

Make a folder, then run one line.

**macOS / Linux**

```bash
mkdir my-app && cd my-app && git init
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --onboard
```

**Windows (PowerShell)**

```powershell
mkdir my-app; cd my-app; git init
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Onboard
```

Open the folder in your AI assistant and type `/ag`. It tells you the next step.

## 🧭 2. A project you are already building

Go into your project folder, then run one line. Your files and your own edits are kept.

Setup adds rules to your AI agent files (such as `AGENTS.md` and `CLAUDE.md`) and hooks that keep the map current. It asks before adding the git hooks that can block a commit or push. It also leaves `[TODO]` placeholders in `docs/` for you to fill in, and lists them when it finishes.

**macOS / Linux**

```bash
cd path/to/your-project
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --onboard
```

**Windows (PowerShell)**

```powershell
cd path\to\your-project
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Onboard
```

Then see your project as a map:

```bash
agtoosa graph view --serve --open
```

## 🔄 3. Keep Agtoosa updated

```bash
agtoosa update     # get the newest checked release
agtoosa onboard    # run inside each project to refresh its setup
```

To take Agtoosa out of a project, run `agtoosa uninstall` (or `agtoosa offboard`, which does the same). It lists everything setup added, removes it only after your yes, and keeps a backup.

`agtoosa uninstall` touches only the current project unless you add a flag:

```bash
agtoosa uninstall --dry-run   # list what would go; change nothing
agtoosa uninstall             # this project only, after your yes
agtoosa uninstall --global    # also the managed blocks in your home folder
agtoosa uninstall --tool      # also uninstall the tool itself, as the last step
agtoosa uninstall --all       # same as --global --tool
```

`--tool` runs `brew`, `uv tool` or `pipx uninstall agtoosa` for you; for any other install, and on Windows, it prints the command to run.

---

## 🖐️ Six commands

| Command | What it does |
|---|---|
| `agtoosa onboard` | Set up this repository |
| `agtoosa spec` | Write down what you want built |
| `agtoosa next` | Do the one next step (`next auto` builds a ready spec to a branch ready for review) |
| `agtoosa graph trust --json` | Inspect graph coverage, freshness, unresolved references and next steps |
| `agtoosa autonomy status` | Check local run controls and permissions without starting a build |
| `agtoosa query "..."` | Ask about the code |
| `agtoosa status` | See where the project stands |
| `agtoosa ship` | Check finished work and release it |

Run `agtoosa` alone to see where you are. Every other command still works: `agtoosa help all` lists them. Add `--explain` to `query`, `next` or `status` to see how the answer was worked out. The MCP server lists eight everyday tools; `agtoosa mcp --all-tools` lists them all.

---

## 💬 Then just talk to your AI

<img alt="Plan with /ag-plan, build with /ag-build, ship with /ag-ship." src="docs/assets/readme-flow.png">

**Not sure what to do next? Type `/ag`.** Follow it with what you want, such as `/ag add discount codes`. With nothing after it, or as `/ag next`, it does the one next step in your plan.

<!-- AGTOOSA_COMMANDS_START -->
| Command | What it does |
|---|---|
| `/ag` | Start here: turn a plain request into a build-ready spec. With no request, or as `/ag next`, do the one next step in the plan. |
| `/ag-plan` | Turn a request into a build-ready spec with acceptance criteria and tasks. Sets the project up on first use. |
| `/ag-build` | Build the next task of a build-ready spec, check it, and tick it off. Includes the architecture review. |
| `/ag-ship` | Check a finished story is ready and merge it; when it completes a version, publish the release too. |
| `/ag-status` | Show the Master-Plan: what is open and delivered, linked code and tests, plan health with fixes, and the one next step; read-only. |
<!-- AGTOOSA_COMMANDS_END -->

Setup adds these five to Claude Code, OpenCode, Cursor, GitHub Copilot, Windsurf and Gemini CLI. Other assistants: just ask in plain words. Six more commands for advanced users are [added only when you ask](docs/simple-flow.md#advanced-commands).

## 🧠 How the map, the spec and your AI fit together

<img alt="Five steps: scan, spec, context, build, prove, all linked by one project graph" src="docs/assets/how-it-works.png">

1. **Scan.** Agtoosa reads your code, tests and notes on your computer and links them into one map. It only reads files and never runs them.
2. **Spec.** You say what you want. `/ag-plan` turns it into a short spec: clear goals and small tasks. Want a signature on every spec? Turn it on in the [policy](docs/policy.md).
3. **Context.** For each task, the map picks the code, tests and decisions that matter and gives your AI just that. Every line says where it came from.
4. **Build.** Your AI builds one task at a time, runs the tests, and Agtoosa checks the change fits your architecture.
5. **Prove.** Every goal needs a test that proves it. If code changes with no approved spec behind it, or a proof goes missing, the strict check stops it. When everything passes, `/ag-ship`.

Looking at code that is not yours? `agtoosa scan <folder or URL>` builds the same map without changing anything, and suggests specs worth writing. Details and a worked example: [How it works](docs/how-it-works.md).

## 🎬 See it in under a minute

[![Agtoosa explainer: knowledge graph, spec-driven work, automated project management and a coding optimizer](docs/assets/agtoosa-explainer.gif)](docs/assets/agtoosa-explainer.mp4)

## 💡 Why people use it

- **See what breaks before you change it.** Your code becomes a connected map.
- **Your AI stays on track.** Every task starts with a written plan you can read.
- **Less noise for your AI.** It gets the parts that matter, not the whole project.
- **Local by default.** Keep hybrid providers offline or opt into named external providers and hosts. Treat command agents and delivery drivers as trusted programs, not sandboxes.

For multi-story builds, see [verified delivery](docs/architecture/verified-delivery.md).
The [operator guide](docs/verified-loop.md) covers signed work, independent evidence,
pause and recovery, and separate integration and publication permissions.

## 🛟 Stuck?

- **`agtoosa: command not found`**: open a new terminal. If it still fails, add `~/.local/bin` to your PATH.
- **Something looks off**: run `agtoosa status readiness` for a checklist of what is missing.
- **Still stuck**: [open an issue](https://github.com/sky2464/Agtoosa/issues).

---

## 🔧 For power users

You do not need any of this to get started.

<details>
<summary><b>Other ways to install</b></summary>

Install only the command, without setting up a project. This installs the newest release; add `--main` (Windows: `-Main`) for unreleased changes:

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash
```

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | iex
```

Install one exact [release](https://github.com/sky2464/Agtoosa/releases), after checking its checksum:

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --ref v0.0.6
```

```powershell
# Windows (PowerShell)
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Ref v0.0.6
```

All options are in the [install guide](docs/install.md). With a package tool:

```bash
uv tool install git+https://github.com/sky2464/Agtoosa.git
# or
pipx install git+https://github.com/sky2464/Agtoosa.git
```

PDF, image, audio and extra language support are [optional extras](docs/knowledge-coverage.md#optional-adapters-pdf-ocr-audio); `agtoosa update` keeps the ones you installed.

Standalone downloads for macOS, Linux and Windows are on the [latest release](https://github.com/sky2464/Agtoosa/releases/latest). Download the newest one there to update them.

</details>

- [Power user guide](docs/power-users.md): all commands, repository scanning, parallel builds, MCP, CI gate and how it works
- [All guides](docs/README.md): every document, sorted by what you want to do
- [The Simple Flow](docs/simple-flow.md) · [Master Architecture](docs/Master-Architecture.md) · [Capability Matrix](docs/Capability-Matrix.md)
- [Master Plan](docs/Master-Plan.md) · [Releasing](docs/releasing.md) · [Changelog](CHANGELOG.md)

**Coming from the older AgToosa?** The Bash and PowerShell generator lives on in [AgToosa-legacy](https://github.com/sky2464/AgToosa-legacy). To move a project over, run `agtoosa migrate legacy`; see the [migration guide](docs/legacy-migration.md).

Preview legacy project changes with `agtoosa migrate legacy`. Use `agtoosa migrate legacy --apply` to apply the plan, then `agtoosa migrate revert ID` to restore the private backup. A repeat run with no pending changes creates no backup. Commit or stash affected edits first.

Existing criterion IDs such as `TRI-A-001` keep working and are not changed. To convert them to `AC-n`, add `--convert-ids`: it updates every tracked Markdown file and the tests, and lists old IDs that remain in source code without editing them. A spec's own references become `AC-1`; a file that names other stories gets `DEV-7 AC-1`. The old-to-new mapping is saved under `.agtoosa/criterion-aliases/`. `--keep-legacy-ids` is still accepted and is now the default. Use `--skip-case-fix` to keep tracked folder casing and `--keep-legacy-hooks` to defer hook repair. Original AgToosa hooks are removed. A changed or custom hook stays, is listed in the preview and never stops the other repairs; old hooks in `.codex/hooks.json` are listed too, for you to remove. Conflicting paths require review. `agtoosa doctor` reports all of this without applying repairs.

If an existing graph was built before table support, run `agtoosa graph build --clean` once after upgrading to refresh unchanged specs. Ordinary workflow reads do not rewrite the documents.

### Updating the tool and current project

Run `agtoosa update --check` for read-only inspection. Both `update` and `upgrade` install checked releases and apply verified repairs in the current project by default. Use `--confirm` for one combined prompt, `--yes` for unattended execution, or `--no-migrate` for tool-only installation. The migration options above also work here. Breaking versions require `--accept-breaking`; allowing an unverified download disables automatic repair. Source checkouts use the separate pull/reinstall path. `update --check` lists everything that blocks the project repair and exits 1 when anything does. A blocked project still gets the new tool version: its files stay as they are and `update` exits 1. Lines in config or source that still name a renamed folder, such as `Docs/Master-Plan.md` in a YAML file, are listed for you to change. If project repair fails, check the reported installed version and recovery status before retrying.

**Blocked on 0.1.1?** That version checks the project before it installs, so run `agtoosa update --no-migrate` once, then `agtoosa migrate legacy` to preview the repair.

From this checkout use `bin/ag update --check`. To enable `ag update` or `ag upgrade` for an installed CLI, source `. ./scripts/ag_shell_alias.sh` in a POSIX shell. Existing commands named `ag` take priority. In an assistant use `/ag update`, `/ag upgrade` or `/ag update --check` with the same options.

## 🤝 Contributing

See [AGENTS.md](AGENTS.md). [MIT license](LICENSE).

- [Vision and values](VISION_VALUES.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Support](SUPPORT.md) · [Security](SECURITY.md) · [Releasing](RELEASING.md) · [Benchmarks](BENCHMARKS.md)
