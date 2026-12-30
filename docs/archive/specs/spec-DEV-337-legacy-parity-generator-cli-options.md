# DEV-337: Legacy parity: generator CLI options

> **Cycle:** DEV-337  
> **Status:** ✅ Shipped  
> **Target version:** 0.0.7  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Track is product; the next free IDs were used, so this batch is DEV-325 and DEV-333..DEV-339 (IDs assigned by `agtoosa spec new`).
- Legacy source: [https://github.com/sky2464/AgToosa-legacy](https://github.com/sky2464/AgToosa-legacy) at v0.3.64 (Bash/PowerShell generator: `agtoosa.sh`, `lib/*.sh`, `template/Docs/`, `packs/`, `data/contracts/`).
- Already at parity: lifecycle commands, registry, catalog, tracker, interchange (BMAD/Kiro/OpenSpec/Spec Kit), evidence, policy, doctor, update/migrate, keep-awake, platform adapters, `agtoosa migrate legacy`.
- `project.dependencies = []` and the tier rules in `agtoosa/review/intelligence.py` bind every task; Tier 2 (`workflow/`) never imports Tier 1 (`cli/`).
- Adapter drift (5 files reported by `agtoosa parity`) is tracked separately as TASK-001, not in these specs.
- `agtoosa workspace list` and `agtoosa scaffold patterns` already exist, so those two only need checking and a mapping row; `scaffold --list` becomes `scaffold patterns`.
- `agtoosa setup` is an alias of `agent-init`, handled by `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py`. It has `--target` and `--no-git-hooks`, and no undo.
- `agtoosa migrate legacy` already keeps a backup and manifest per run and restores byte for byte. Setup transactions use the same design. `agtoosa/workflow/checkpoints.py` is about human sign-off and has nothing to do with it.
- `agtoosa update` is `cmd_update` in `agtoosa/cli/main.py`. It installs the newest `main`, not a release, and checks nothing. The guard therefore changes what a plain `agtoosa update` installs.

### Asked and answered

- **Q1**: How should the legacy gaps be split into specs? — **Answer:** One spec per category (8 specs; adapter drift becomes a small task).
- **Q2**: What should 'match legacy' mean in the criteria? — **Answer:** Python-native equivalent: same capability through the `agtoosa` CLI, stdlib only, no shell ports.

### Assumptions

- Mapping: `--route-hint` -> `agtoosa next --hint`; `--status-line` -> `agtoosa live-status --line`; `--transaction-*` -> `agtoosa setup transaction status|recover`; `--only/--clean/--reinstall` -> `agtoosa setup --only <part> --clean`; `--list-template-files` -> `agtoosa scaffold patterns`; `--allow-unverified/--accept-breaking` -> `agtoosa update` flags; `--projects` -> `agtoosa workspace list`.
- "Breaking" means a higher major version, or a higher minor version while the major is 0.
- `--sync-test-copy` is dropped: it was a legacy test helper.
- Legacy flag and file names are not kept as aliases; `docs/legacy-migration.md` gains a mapping row instead.
- Every new command supports `--json` and runs offline unless a flag says otherwise.

## 1. Goal Contract

- Outcome: Legacy generator options without an equivalent get Python-native commands: route hint, status line, install transactions with recovery, scoped reinstall, template file listing, guarded updates and a multi-project view.
- Success proof: `python -m pytest tests/test_generator_options.py -q` passes and `agtoosa help all` lists each command.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa next --hint` prints one line naming the next command and why.
- **AC-2**: `agtoosa live-status --line` prints a single status line under 120 characters for shell prompts, and an empty line when no agent runs.
- **AC-3**: Every `agtoosa setup` run is a transaction; `agtoosa setup transaction status` lists them and `agtoosa setup transaction recover <id>` restores the prior tree byte for byte. It refuses when those files were edited since, unless `--force`. An AI agent under the guard cannot recover, because that can remove the guard.
- **AC-4**: `agtoosa update` installs the newest GitHub release after checking the wheel's SHA-256. It refuses a release it cannot verify unless `--allow-unverified`, and a breaking version unless `--accept-breaking`. A checksum that does not match is refused even with the flag. Inside a source checkout it still pulls and reinstalls, unless the copy is a uv or pipx tool, as before.
- **AC-5**: `agtoosa setup --only <part> --clean` reinstalls one part and touches no other file. It is documented in the mapping table with `agtoosa scaffold patterns` and `agtoosa workspace list`.

## 3. Tasks

- [x] **Task 1**: Do: add the next hint and the status line. Change only: `agtoosa/workflow/next_router.py`, `agtoosa/workflow/live_status.py`, `agtoosa/cli/next_cmd.py`, `agtoosa/cli/ops_cmds.py`, `agtoosa/cli/main.py`, `tests/test_generator_options.py`. Leave alone: routing rules; `live-status record` and `show`. Test: output shape and length. Done when: `python -m pytest tests/test_generator_options.py -q` passes. (AC-1, AC-2)
- [x] **Task 2**: Do: back up every file setup is about to write and add status and recover. Change only: `agtoosa/workflow/setup_transactions.py`, `agtoosa/workflow/hook_guard.py`, `agtoosa/workflow/doctor.py`, `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/cli/main.py`, `tests/test_generator_options.py`. Leave alone: migrate transactions. Test: a setup stopped halfway recovers; an edited file is refused. Done when: `python -m pytest tests/test_generator_options.py -q` passes. (AC-3)
- [x] **Task 3**: Do: add `--only` and `--clean` inside the same transaction. Change only: `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/cli/main.py`, `tests/test_generator_options.py`. Leave alone: text a person wrote around the managed rules block. Test: other parts stay byte-identical. Done when: `python -m pytest tests/test_generator_options.py -q` passes. (AC-5)
- [x] **Task 4**: Do: move the update code to its own module and add the release check and the two flags. Change only: `agtoosa/workflow/self_update.py`, `agtoosa/cli/main.py`, `tests/test_generator_options.py`, `tests/test_install_source.py`, `tests/test_verified_cli_c.py`. Leave alone: the release workflow. Test with a fake opener, no real network: bad checksum, missing checksum, breaking version, and the source checkout path. Done when: `python -m pytest tests/test_generator_options.py -q` passes. (AC-4)
- [x] **Task 5**: Do: add the mapping rows. Change only: `docs/legacy-migration.md`, `tests/test_generator_options.py`. Leave alone: `docs/legacy-migration-ledger.md`. Test: every command in the table exists in the parser. Done when: `python -m pytest tests/test_generator_options.py -q` passes. (AC-5)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| update download | Tampering in transit or a damaged file | HTTPS and SHA-256 check, opt-out only by explicit flag. Releases are not signed, so this does not protect against a compromised GitHub account |
| transaction backup | Information disclosure | backups stay in `.agtoosa/`, gitignored |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | each setup run records its files and hashes under `.agtoosa/setup-transactions/`; updates are noted in `.agtoosa/commands.jsonl` |
| all boundaries | Information disclosure | secret redaction via `agtoosa/core/security.py` and workspace-boundary checks |
| all boundaries | Denial of service | size and timeout limits on every read |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True, no setuid |

## Observability

- Each setup run keeps a record with its state and file hashes; `agtoosa doctor` warns when the last one did not finish. `agtoosa update` adds one line to `.agtoosa/commands.jsonl` (DEV-334). The hint and the status line keep no log, because a shell prompt runs them all the time.

## 4. Dependencies

- None.

## Approval

- 2026-12-25: approved by Navid (spec 3315d35c161e), recorded by an agent
- 2026-12-30: approved by Claude (spec 2a79018979fc), recorded by an agent

## Amendments

- 2026-12-30: checked against the code after DEV-320 to DEV-324 and DEV-341: drop the two options that already exist, point setup, update and live-status at the files that hold them, and use the release checksum because releases are not signed. Status is Planned until the build starts, because the drift gate blocks a build-ready spec that has no tests yet. Run `agtoosa spec approve DEV-337` as the first step of the build.
- 2026-12-30: DEV-346 made `agtoosa update` keep the optional extras already installed. When Task 4 moves the update code and installs a checked release wheel, build the package text with `install_source.package_spec(extras, source=<wheel URL or path>)` so extras are still kept, and keep `tests/test_install_source.py` passing.
- 2026-12-30: built. A mismatched checksum is always refused. Parts are `rules`, `skills` (with slash commands), `guard` and `hooks`; `hooks` keeps the DEV-344 rule that blocking hooks need a yes. Recovering is for people only under the guard. The same or an older release is not installed, so a copy built from `main` is never downgraded. `tests/test_install_source.py` and `tests/test_verified_cli_c.py` now expect the release wheel instead of the `main` address.
