# Delivery tools: handoff, lanes, tracker, baseline, registry, interchange

Network matrix: everything below is **offline** except `registry --online` (an https index, only if the policy allows the host), `tracker sync` (reads issues through the `gh` CLI unless you pass `--existing`; writes only with `--apply`) and nothing else.

## Handoff capsules (DEV-235)
`agtoosa handoff DEV-n [--files GLOB]... [-o file]` writes a capsule: acceptance criteria, open tasks, owned files (default: the spec's work packages), budgets and verify commands. It refuses protected paths (`.agtoosa/`, `.git/`, outside the repository), paths the policy denies, and anything that looks like a credential.
The agent returns an envelope: `{"capsule_id", "changed_files", "evidence": [{"ac", "proof"}], "commands": [{"cmd", "exit_code"}]}`.
`agtoosa import check CAPSULE RESULT` reports tampering, edits outside the owned files, file names that are not a plain path to a project file (such as `src/../x`), too many files, ACs without evidence, verify commands not run or failing, and secrets. `import run` records acceptance only when the check is clean.

`agtoosa proof verify DEV-n --json` reports file integrity (`integrity_ok`), run exit status (`execution_ok`) and current criterion coverage (`coverage_ok`) separately. A failed run can have intact files. The default still rejects failed runs, stale specs, missing evidence and hash mismatches. Add `--strict` to also reject partial coverage.

`agtoosa capsule pack|return|verify DEV-n` wraps these steps, exports Markdown too and detects later changes; see [Proof commands](proof-commands.md).

## Session handoff (`/ag-handoff`)
`agtoosa handoff --session [--note "..."]` writes a local markdown snapshot at `docs/handoffs/SESSION.md` for clearing AI sessions: current lifecycle decision from the Master-Plan/specs, active story and open tasks, evidence summary, recent git commits, uncommitted changes and session-only notes. Notes are secret-redacted and written through `safe_write`; rerunning replaces the file with current state.

## Work packages and lanes (DEV-236)
Add a table to the spec when two or more parts can be built separately:

```
## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | API | 1.1 | - | `src/api/**`, `tests/test_api.py` | `pytest tests/test_api.py -q` | builder | standard |
| WP-2 | Client | 1.2 | WP-1 | `src/client.py` | `pytest tests/test_client.py -q` | builder | fast |
```

`title` and `tasks` are optional. Role names and the tiers fast, standard and deep are those of `agtoosa roles`. Write a pipe inside a cell as `\|`. The bullet form `- **WP-1**: Title | files: src/api/** | depends: WP-2` still works and also takes `verify:`, `role:` and `tier:`. A package without its own verification uses the commands under `## Verify`.

`agtoosa plan check-parallel DEV-n` (or `--all`, `--json`) shows the waves. It fails when two unordered packages own the same path, and `agtoosa spec approve` refuses such a spec. Packages that share no file but are coupled in the code graph go into separate waves, with the reason. Coupled means that one uses code the other owns, or that the same other code uses both. An unresolved link counts only when it may lead into the other package, so standard library calls do not. `build --dispatch` is stricter: there any unresolved link makes packages run one at a time (see [agent-runs.md](agent-runs.md)).

Lanes are for agents you or your host start (DEV-340):

1. `agtoosa lane create DEV-n` opens one git worktree per package of the next wave under `.agtoosa/lanes/`, with a handoff file beside it: criteria, owned paths, verification, role and tier, secrets redacted. A lane holds tracked files only, and tracked files with a credential name (`.env`, `*.pem`) are left out.
2. Each agent works in its lane and commits there.
3. `agtoosa lane merge DEV-n [--cleanup]` checks each lane in a scratch worktree, merged with the work before it, and moves your branch only when that passes. Run `agtoosa graph build` and `lane create` again for the next wave.

`lane merge` refuses a lane, and keeps it, when it has uncommitted changes, changed a file outside its owned files (tests included), touched specs, the Master-Plan, `docs/plan/` or another protected file, conflicts, or fails `agtoosa ci review --strict` or its verification. Other lanes of that wave may still merge; later waves do not. The output lists what is merged. Verification commands come from the committed spec and run without a shell, with a 15 minute limit each. They run with your user's permissions: this is not a sandbox. `--cleanup` removes the lanes that are merged; nothing else does.

When lanes cannot start (no worktree support, `AGTOOSA_LANES=off`, uncommitted changes, or no configured agent for `--dispatch`), the command prints `Parallel lanes ran sequentially: <reason>.` and the one-task command, starts nothing and exits 0. `.agtoosa/lanes/log.jsonl` records every plan, merge, refusal and fallback.

The Master-Plan queue has a `Parallel` column: `safe` (some packages can run together), `serial: <reason>` or `n/a` (no packages, or one). `agtoosa plan sync` fills it, and a plan without the column works as before. `agtoosa next pick` also names stories that can be built at the same time: they name their files, share none, wait for no open story and are not coupled in the graph.

## Tracker mirror (DEV-238)
`agtoosa tracker export` writes a deterministic neutral JSON. `tracker import FILE` only writes a pending proposal under `.agtoosa/proposals/`; accept changes with `spec amend`.

`tracker sync` keeps GitHub issues matching `docs/Master-Plan.md`, which stays the source of truth. It previews by default. It matches existing issues (story marker, `agtoosa:DEV-n` label, title, epic range) before creating any, leaves similar wording for you to decide with `--link DEV-n=123` or `--create DEV-n`, and reports changes made on GitHub as proposals (`--decline DEV-n` pushes the plan's value). `--apply` writes only its managed block, the status and story labels, a missing title prefix and the open or closed state. `agtoosa tracker enable` installs the opt-in `ag-sync` skill; nothing runs it automatically.

## Baseline and drift (DEV-239)
`agtoosa baseline freeze` records file hashes; `agtoosa drift assess` reports added, changed and removed files and suggests rigor `light`, `normal` or `deep` (using graph dependents when a graph exists). It never blocks unless `.agtoosa/rigor.json` says `{"block_on": "deep"}`. `--provider git-inventory` measures with git's file list instead, so ignored build output does not count, and saves the report; see [Proof commands](proof-commands.md).

## Registry and catalog (DEV-234)
`agtoosa registry list|search|show|install|validate NAME` and `agtoosa catalog`. Installing prints the preview and needs `--yes`; the pack is verified against its SHA-256 in the index and refused on mismatch. Offline, `list` shows what is installed. Packs are markdown skills with front matter; writes stay inside `.agtoosa/packs/NAME/`.

Official packs (DEV-333): `api`, `infra`, `react`, `security`, `web`, `ext-ml-pipeline` and `ext-react-native`, plus the presets `web-stack` and `preset-fullstack-ml`. Each extension has its rules (`SKILL.md`), a worked example, what it works with, who maintains it, and a `manifest.json` listing its files. An installed pack is not replaced by a preset that includes it; run `agtoosa registry install NAME --yes` again to get a newer version.

`agtoosa registry validate [NAME|FOLDER] [--json]` compares every official pack, one pack, or a folder of your own packs with its `manifest.json`: required fields, version, a missing or extra file, a path that leaves the pack, front matter, size and anything that looks like a credential. It exits 1 when it finds a problem.
Authoring a pack: a JSON object `{"name", "version", "kind": "extension"|"preset", "summary", "files": {"path.md": "---\nname: ...\ndescription: ...\n---\n..."}, "includes": []}`; publish its SHA-256 in your index.

## Interchange (DEV-240)
`agtoosa interchange export speckit|openspec|bmad|kiro DEV-n -o DIR` writes the framework's layout and prints a loss report (always: work packages, tracker link, priority; plus status or notes where the framework has no place for them). Kiro `tasks.md` keeps task dependencies as a `_Depends: 1, 2_` line under the task, an Agtoosa convention that Kiro itself does not document. `interchange import FRAMEWORK DIR` only writes a pending proposal; Kiro steering files are read as notes.
