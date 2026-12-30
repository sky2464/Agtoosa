# DEV-325: Legacy parity: Windows install and bootstrap

> **Cycle:** DEV-325  
> **Status:** Build-ready  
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
- The root already has `install.sh`, `install.ps1` and the shims `bootstrap.sh` and `bootstrap.ps1`. They install the newest `main` and ignore `--ref`, so this story adds pinning to them instead of new files under `scripts/`.
- Each release attaches the wheel with a `.sha256` file. Release tags and binaries are not signed, so the check is the checksum, not a signature.
- `.github/workflows/ci.yml` builds the container image (DEV-323). The test jobs are in `.github/workflows/pytest.yml`, all on Linux.

### Asked and answered

- **Q1**: How should the legacy gaps be split into specs? — **Answer:** One spec per category (8 specs; adapter drift becomes a small task).
- **Q2**: What should 'match legacy' mean in the criteria? — **Answer:** Python-native equivalent: same capability through the `agtoosa` CLI, stdlib only, no shell ports.

### Assumptions

- A pinned install uses the release wheel through `uv`, `pipx` or a user venv, in the order the installers use today; no Git Bash requirement.
- Without a ref, the installers keep installing the newest `main`, as the README says today.
- CI adds a `windows-latest` job running the suite without grammars.
- Legacy flag and file names are not kept as aliases; `docs/legacy-migration.md` gains a mapping row instead.
- Every new command supports `--json` and runs offline unless a flag says otherwise.

## 1. Goal Contract

- Outcome: Windows users can install and run Agtoosa with one PowerShell command, as legacy `bootstrap.ps1` allowed.
- Success proof: `python -m pytest tests/test_bootstrap_windows.py -q` passes, the Windows CI job is green, and the README shows a tested PowerShell one-liner.

## 2. Acceptance Criteria

- **AC-1**: `install.ps1 -Ref vX.Y.Z` downloads that release's wheel, checks its SHA-256 against the release's `.sha256` file, installs it and prints `agtoosa version`. It refuses a ref that has no release and a wheel whose checksum is missing or different, and leaves the installed copy unchanged.
- **AC-2**: `install.sh --ref vX.Y.Z` installs, checks and refuses in the same way on macOS and Linux.
- **AC-3**: `bootstrap.ps1 -Ref` and `bootstrap.sh --ref` pass the ref on, so each installs the named version. It is never ignored.
- **AC-4**: A `windows-latest` CI job runs the full suite to the end (it no longer aborts), and the Windows failures found while building this story are fixed: pid checks never send Ctrl+C, test commands keep Windows paths, and text files are read and written as UTF-8. The remaining Windows failures move to DEV-351.
- **AC-5**: README and `docs/install.md` list macOS, Linux and Windows commands, with and without a pinned version; a doc test fails if any is missing.

## 3. Tasks

- [x] **Task 1**: Do: add ref pinning, the checksum check and a dry-run mode that prints the plan and installs nothing. Change only: `install.ps1`, `install.sh`, `tests/test_bootstrap_windows.py`. Leave alone: the install order and the unpinned path. Test: run `install.sh` against a local fixture release with a good, missing and wrong checksum and an unknown ref; check `install.ps1` the same way when PowerShell is present. Done when: `python -m pytest tests/test_bootstrap_windows.py -q` passes. (AC-1, AC-2)
- [x] **Task 2**: Do: pass the ref through the two shims. Change only: `bootstrap.ps1`, `bootstrap.sh`, `tests/test_bootstrap_windows.py`. Leave alone: other legacy flags, which stay ignored. Test: the shim calls the installer with the same ref. Done when: `python -m pytest tests/test_bootstrap_windows.py -q` passes. (AC-3)
- [x] **Task 3**: Do: add the Windows test job and fix the path or encoding failures it finds; if a fix needs a file not named here, amend this spec first. Change only: `.github/workflows/pytest.yml`, `tests/test_auto_refresh.py`, `tests/test_bootstrap_windows.py`, `agtoosa/__main__.py`, `agtoosa/benchmark/harness.py`, `agtoosa/c4/sync.py`, `agtoosa/cli/delivery_cmds.py`, `agtoosa/cli/graph_cmd.py`, `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/cli/main.py`, `agtoosa/cli/ops_cmds.py`, `agtoosa/core/evidence.py`, `agtoosa/core/lifecycle.py`, `agtoosa/parser/__init__.py`, `agtoosa/parser/doc_parser.py`, `agtoosa/parser/frameworks.py`, `agtoosa/parser/js_ts_parser.py`, `agtoosa/parser/multimodal/derived.py`, `agtoosa/parser/multimodal/diagram_parser.py`, `agtoosa/parser/multimodal/doc_ingester.py`, `agtoosa/parser/polyglot_parser.py`, `agtoosa/parser/python_parser.py`, `agtoosa/parser/rationale.py`, `agtoosa/parser/scanner.py`, `agtoosa/parser/shell_parser.py`, `agtoosa/parser/swift_parser.py`, `agtoosa/refactor/engine.py`, `agtoosa/refactor/prune.py`, `agtoosa/repair/agent.py`, `agtoosa/review/freshness.py`, `agtoosa/review/guard.py`, `agtoosa/review/intelligence.py`, `agtoosa/semantic/guard.py`, `agtoosa/watcher/watcher.py`, `agtoosa/workflow/auto_refresh.py`, `agtoosa/workflow/build_loop.py`, `agtoosa/workflow/checkpoints.py`, `agtoosa/workflow/compliance.py`, `agtoosa/workflow/context_evidence.py`, `agtoosa/workflow/debug_qa.py`, `agtoosa/workflow/devtools.py`, `agtoosa/workflow/dispatch.py`, `agtoosa/workflow/dispatch_recovery.py`, `agtoosa/workflow/doctor.py`, `agtoosa/workflow/evidence_cohort.py`, `agtoosa/workflow/intake.py`, `agtoosa/workflow/legacy_migrate.py`, `agtoosa/workflow/onboard.py`, `agtoosa/workflow/other_copies.py`, `agtoosa/workflow/plan_health.py`, `agtoosa/workflow/plan_report.py`, `agtoosa/workflow/project_manager.py`, `agtoosa/workflow/receipts.py`, `agtoosa/workflow/release_plan.py`, `agtoosa/workflow/revert.py`, `agtoosa/workflow/run_queue.py`, `agtoosa/workflow/scan.py`, `agtoosa/workflow/session_handoff.py`, `agtoosa/workflow/ship_phase.py`, `agtoosa/workflow/spec_authoring.py`, `agtoosa/workflow/testing_scope.py`, `agtoosa/workflow/verify.py`, `agtoosa/workflow/work_packages.py`, `scripts/paired_eval.py`, `scripts/replay_context_selection.py`, `agtoosa/core/local_process.py`, `agtoosa/core/agent_rules.py`, `agtoosa/core/safe_write.py`, `agtoosa/graph/server.py`, `agtoosa/watcher/hooks.py`, `agtoosa/workflow/hook_guard.py`, `agtoosa/workflow/offboard.py`, `.gitattributes`, `tests/` (UTF-8 reads and writes), `tests/test_windows_portability.py`, `docs/architecture-map.md`. Leave alone: tier rules; do not skip tests to get green. Test: the suite and `install.ps1 -Ref` in dry-run mode on windows-latest. Done when: the Windows job runs the whole suite without aborting and `python -m pytest tests/test_windows_portability.py tests/test_bootstrap_windows.py -q` passes; the job turns green in DEV-351. (AC-1, AC-4)
- [x] **Task 4**: Do: document the install matrix. Change only: `README.md`, `docs/install.md`, `docs/legacy-migration.md`, `tests/test_docs_links.py`. Leave alone: the translated READMEs. Test: the doc test fails when one command is removed. Done when: `python -m pytest tests/test_docs_links.py -q` passes. (AC-5)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| installer download | Tampering in transit or a damaged file | HTTPS only, pinned tag plus SHA-256 check, refuse mismatch. The checksum comes from the same release, so it does not protect against a compromised GitHub account |
| PowerShell execution | Elevation via execution policy bypass | script is per-user, never requests admin |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | structured run log with engine version and inputs hash |
| all boundaries | Information disclosure | secret redaction via `agtoosa/core/security.py` and workspace-boundary checks |
| all boundaries | Denial of service | size and timeout limits on every read |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True, no setuid |

## Observability

- Each command logs one structured line (command, story, status, duration_ms), never content or secrets; failures show in `agtoosa doctor`.

## 4. Dependencies

- None.

## Approval

- 2026-12-25: approved by Navid (spec 8083d117d076), recorded by an agent
- 2026-12-30: approved by Claude (spec 2187bda83490), recorded by an agent
- 2026-12-30: approved by Claude (spec d405aa89ffa7), recorded by an agent
- 2026-12-30: approved by Claude (spec 4438fed1d3fb), recorded by an agent
- 2026-12-30: approved by Navid (split approved in chat), recorded by Computer (spec 19e20aaefbd3), recorded by an agent
- 2026-12-30: approved by Navid (split approved in chat), recorded by Computer (spec 903cb24e505c), recorded by an agent

## Amendments

- 2026-12-30: checked against the code after DEV-320 to DEV-324 and DEV-341: point the tasks at the installers that already exist, replace "unsigned" with the checksum the releases really have, split the shims into their own criterion, and name the right CI file. Status is Planned until the build starts, because the drift gate blocks a build-ready spec that has no tests yet. Run `agtoosa spec approve DEV-325` as the first step of the build.
- 2026-12-30: The first Windows run failed because the package used the system text encoding, backslash paths, POSIX command splitting and os.kill(pid, 0), which sends Ctrl+C on Windows. Task 3 therefore names every file that needed the fix. A test keeps new code from bringing these back. (after approval; needs re-approval)
- 2026-12-30: The full Windows run then found that setup and offboard turned a CRLF file into LF, git hooks were written with CRLF, two Studios could share one port, and a reused process id was not noticed. Task 3 names those files too. (after approval; needs re-approval)
- 2026-12-30: Merged with PR #294 (the same story built by a Claude session). Split per Navid (2026-12-30): a green Windows job moves to DEV-351; AC-4 here covers the job running to the end and the fixes made so far. (after approval; needs re-approval)
- 2026-12-30: The follow-up story got id DEV-351. (after approval; needs re-approval)
