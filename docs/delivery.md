# Delivery tools: handoff, lanes, tracker, baseline, registry, interchange

Network matrix: everything below is **offline** except `registry --online` (an https index, only if the policy allows the host), `tracker sync` (reads issues through the `gh` CLI unless you pass `--existing`; writes only with `--apply`) and nothing else.

## Handoff capsules (DEV-235)
`agtoosa handoff DEV-n [--files GLOB]... [-o file]` writes a capsule: acceptance criteria, open tasks, owned files (default: the spec's work packages), budgets and verify commands. It refuses protected paths (`.agtoosa/`, `.git/`, outside the repository), paths the policy denies, and anything that looks like a credential.
The agent returns an envelope: `{"capsule_id", "changed_files", "evidence": [{"ac", "proof"}], "commands": [{"cmd", "exit_code"}]}`.
`agtoosa import check CAPSULE RESULT` reports tampering, edits outside the owned files, too many files, ACs without evidence, verify commands not run or failing, and secrets. `import run` records acceptance only when the check is clean.

## Session handoff (`/ag-handoff`)
`agtoosa handoff --session [--note "..."]` writes a local markdown snapshot at `docs/handoffs/SESSION.md` for clearing AI sessions: current lifecycle decision from the Master-Plan/specs, active story and open tasks, evidence summary, recent git commits, uncommitted changes and session-only notes. Notes are secret-redacted and written through `safe_write`; rerunning replaces the file with current state.

## Work packages and lanes (DEV-236)
Add a `## Work packages` section to a spec: `- **WP-1**: Title | files: src/api/** | depends: WP-2`. Overlapping ownership between unordered packages is rejected at plan time. `agtoosa lane plan|create|status|merge DEV-n` wraps git worktrees under `.agtoosa/lanes/` and merges in dependency order; it refuses a dirty tree and aborts a conflicting merge. When worktrees are unavailable (or `AGTOOSA_LANES=off`) the plan falls back to sequential and logs why in `.agtoosa/lanes/log.jsonl`.

## Tracker mirror (DEV-238)
`agtoosa tracker export` writes a deterministic neutral JSON. `tracker import FILE` only writes a pending proposal under `.agtoosa/proposals/`; accept changes with `spec amend`.

`tracker sync` keeps GitHub issues matching `docs/Master-Plan.md`, which stays the source of truth. It previews by default. It matches existing issues (story marker, `agtoosa:DEV-n` label, title, epic range) before creating any, leaves similar wording for you to decide with `--link DEV-n=123` or `--create DEV-n`, and reports changes made on GitHub as proposals (`--decline DEV-n` pushes the plan's value). `--apply` writes only its managed block, the status and story labels, a missing title prefix and the open or closed state. `agtoosa tracker enable` installs the opt-in `ag-sync` skill; nothing runs it automatically.

## Baseline and drift (DEV-239)
`agtoosa baseline freeze` records file hashes; `agtoosa drift assess` reports added, changed and removed files and suggests rigor `light`, `normal` or `deep` (using graph dependents when a graph exists). It never blocks unless `.agtoosa/rigor.json` says `{"block_on": "deep"}`.

## Registry and catalog (DEV-234)
`agtoosa registry list|search|show|install|validate NAME` and `agtoosa catalog`. Installing prints the preview and needs `--yes`; the pack is verified against its SHA-256 in the index and refused on mismatch. Offline, `list` shows what is installed. Packs are markdown skills with front matter; writes stay inside `.agtoosa/packs/NAME/`.

Official packs (DEV-333): `api`, `infra`, `react`, `security`, `web`, `ext-ml-pipeline` and `ext-react-native`, plus the presets `web-stack` and `preset-fullstack-ml`. Each extension has its rules (`SKILL.md`), a worked example, what it works with, who maintains it, and a `manifest.json` listing its files. An installed pack is not replaced by a preset that includes it; run `agtoosa registry install NAME --yes` again to get a newer version.

`agtoosa registry validate [NAME|FOLDER] [--json]` compares every official pack, one pack, or a folder of your own packs with its `manifest.json`: required fields, version, a missing or extra file, a path that leaves the pack, front matter, size and anything that looks like a credential. It exits 1 when it finds a problem.
Authoring a pack: a JSON object `{"name", "version", "kind": "extension"|"preset", "summary", "files": {"path.md": "---\nname: ...\ndescription: ...\n---\n..."}, "includes": []}`; publish its SHA-256 in your index.

## Interchange (DEV-240)
`agtoosa interchange export speckit|openspec|bmad|kiro DEV-n -o DIR` writes the framework's layout and prints a loss report (always: work packages, tracker link, priority; plus status or notes where the framework has no place for them). `interchange import FRAMEWORK DIR` only writes a pending proposal; Kiro steering files are read as notes.
