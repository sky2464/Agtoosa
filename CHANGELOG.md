# Changelog

## Unreleased

- The `ocr` extra now needs Pillow 13.1.0 or newer, which fixes CVE-2026-137940. Agtoosa never ran the affected code.
- Pull requests to Agtoosa fail when they add a dependency version with a known vulnerability, and Dependabot proposes updates every week (`docs/dependency-security.md`).

## 0.1.11 - 2027-01-02

- `agtoosa next` suggests shipping only when the last review covers the current code. Otherwise it asks for a new review and says why, the same as Studio.
- `agtoosa build DEV-n --done --test "<command>"` now finishes a whole task: it refreshes the graph, runs the strict review and the test, and commits the files the task names. It stops at the first failure with nothing ticked or committed, and lists changed files it left out. A review warning now stops it too.
- New: `agtoosa ship follow-up` shows failed checks, a version that is not published yet and an outdated Homebrew formula, each with its next step. `/ag` and `/ag-status` run it when they start.
- DEV-430: Suggest shipping only when the review is current (`docs/archive/specs/spec-DEV-430-suggest-shipping-only-when-the-review-is-current.md`)
- DEV-429: Finish a task with one command (`docs/archive/specs/spec-DEV-429-finish-a-task-with-one-command.md`)
- DEV-431: Show failed checks and unfinished releases after shipping (`docs/archive/specs/spec-DEV-431-show-failed-checks-and-unfinished-releases-after-shipping.md`)

## 0.1.10 - 2027-01-02

- Studio has a new look: a left sidebar, one set of Graph tabs, plain words, and layouts that fit desktop, tablet and phone widths. The Simple and Advanced switch and the top metrics strip are gone. The design is in `docs/design/studio/DESIGN.md`.
- Studio no longer shows a blocked or out-of-date review as passed. Home and Graph show the same result, its reasons, and the command that helps. `agtoosa review` now saves its reasons, commit and time.
- Studio no longer shows figures it did not measure. Plan gives dates only when a story and everything before it has an estimate, and Graph lists what lowered the grade with its points.
- Home, Plan and Specs list the same open stories. Specs also holds every finished story, with a filter.
- DEV-426: Studio never shows a wrong status (`docs/archive/specs/spec-DEV-426-studio-never-shows-a-wrong-status.md`)
- DEV-427: Studio's calm new look and layout (`docs/archive/specs/spec-DEV-427-studio-s-calm-new-look-and-layout.md`)
- DEV-428: Studio says what to do in plain words (`docs/archive/specs/spec-DEV-428-studio-says-what-to-do-in-plain-words.md`)

## 0.1.9 - 2027-01-02

- DEV-425: Clear Intel Mac brew error and quieter self-index tip (`docs/archive/specs/spec-DEV-425-clear-intel-mac-brew-error-and-quieter-self-index-tip.md`)
- DEV-419: Ship returns once auto-merge is on (`docs/archive/specs/spec-DEV-419-ship-returns-once-auto-merge-is-on.md`)
- DEV-420: Tag releases after merge in CI (`docs/archive/specs/spec-DEV-420-tag-releases-after-merge-in-ci.md`)
- DEV-421: Only fast checks block merging (`docs/archive/specs/spec-DEV-421-only-fast-checks-block-merging.md`)
- DEV-422: Build records proof so ship starts ready (`docs/archive/specs/spec-DEV-422-build-records-proof-so-ship-starts-ready.md`)
- DEV-424: Faster releases without the Intel Mac build (`docs/archive/specs/spec-DEV-424-faster-releases-without-intel-mac.md`)

## 0.1.8 - 2027-01-01

- First published release of the 0.1.7 work below (DEV-409 to DEV-418): the `v0.1.7` tag exists, but its release was never published because a test on `main` failed on Windows.
- Fix: the platform install test no longer writes its uninstall backup into the real home folder.
- DEV-423: Moving a story to another release is not spec drift (`docs/archive/specs/spec-DEV-423-moving-a-story-to-another-release-is-not-spec-drift.md`)

## 0.1.7 - 2027-01-01

- DEV-409: Route ordinary project requests without slash commands (`docs/archive/specs/spec-DEV-409-route-ordinary-project-requests-without-slash-commands.md`)
- DEV-410: Activate reversible Autopilot in new and existing projects (`docs/archive/specs/spec-DEV-410-activate-reversible-autopilot-in-new-and-existing-projects.md`)
- DEV-411: Select a risk-based fast path for each change (`docs/archive/specs/spec-DEV-411-select-a-risk-based-fast-path-for-each-change.md`)
- DEV-412: Complete a requested change in one conversation (`docs/archive/specs/spec-DEV-412-complete-a-requested-change-in-one-conversation.md`)
- DEV-413: Refresh changed graph slices and reuse valid verification evidence (`docs/archive/specs/spec-DEV-413-refresh-changed-graph-slices-and-reuse-valid-verification-ev.md`)
- DEV-414: Report outcomes quietly with optional engineering detail (`docs/archive/specs/spec-DEV-414-report-outcomes-quietly-with-optional-engineering-detail.md`)
- DEV-415: Hand off release builds after a verified tag push (`docs/archive/specs/spec-DEV-415-hand-off-release-builds-after-a-verified-tag-push.md`)
- DEV-416: Resume interrupted work across assistant sessions (`docs/archive/specs/spec-DEV-416-resume-interrupted-work-across-assistant-sessions.md`)
- DEV-417: Capture requested ideas and explain real prerequisites (`docs/archive/specs/spec-DEV-417-capture-requested-ideas-and-explain-real-prerequisites.md`)
- DEV-418: Benchmark workflow friction and guard against regressions (`docs/archive/specs/spec-DEV-418-benchmark-workflow-friction-and-guard-against-regressions.md`)

## 0.1.6 - 2027-01-01

- DEV-407: Uninstall AgToosa from a project, the home folder or the machine (`docs/archive/specs/spec-DEV-407-uninstall-agtoosa-from-a-project-the-home-folder-or-the-mach.md`)
- DEV-408: Make the legacy migration preview readable and let it fix old paths (`docs/archive/specs/spec-DEV-408-make-the-legacy-migration-preview-readable-and-let-it-fix-ol.md`)

## 0.1.5 - 2027-01-01

- DEV-406: Update the public Homebrew tap with each release (`docs/archive/specs/spec-DEV-406-update-the-public-homebrew-tap-with-each-release.md`)

## 0.1.4 - 2026-12-31

- DEV-405: Publish the version as part of ship (`docs/archive/specs/spec-DEV-405-publish-the-version-as-part-of-ship.md`)

## 0.1.3 - 2026-12-31

- DEV-399: Ship a story without repeated checks (`docs/archive/specs/spec-DEV-399-ship-a-story-without-repeated-checks.md`)
- DEV-400: Scale CI to the change and let GitHub merge (`docs/archive/specs/spec-DEV-400-scale-ci-to-the-change-and-let-github-merge.md`)
- DEV-402: Ship with one push and no waiting (`docs/archive/specs/spec-DEV-402-ship-with-one-push-and-no-waiting.md`)
- DEV-401: Run only the tests a change can break (`docs/archive/specs/spec-DEV-401-run-only-the-tests-a-change-can-break.md`)
- DEV-403: Report a timed-out agent as a timeout on every clock (`docs/archive/specs/spec-DEV-403-report-a-timed-out-agent-as-a-timeout-on-every-clock.md`)
- DEV-404: Show code the benchmark cannot time as a notice (`docs/archive/specs/spec-DEV-404-show-code-the-benchmark-cannot-time-as-a-notice.md`)

## 0.1.2 - 2026-12-31

- DEV-396: Migration removes all four original AgToosa hooks. Changed or custom hooks stay, are listed with the reason and no longer stop the other repairs (`docs/archive/specs/spec-DEV-396-recognise-every-original-agtoosa-hook-and-keep-custom-ones-w.md`)
- DEV-397: **Changed default:** criterion IDs such as `TRI-A-001` stay as they are. Add `--convert-ids` to convert them in specs, Markdown and tests; old IDs in source code are listed, not edited (`docs/archive/specs/spec-DEV-397-keep-criterion-ids-by-default-and-make-conversion-an-explici.md`)
- DEV-398: One preview lists every blocker and every line that still names a renamed `Docs/` folder, and a blocked project no longer stops the tool update. **On 0.1.1 with a blocked project?** Run `agtoosa update --no-migrate` once, then `agtoosa migrate legacy` (`docs/archive/specs/spec-DEV-398-show-every-migration-blocker-at-once-and-never-let-a-project.md`)

## 0.1.1 - 2026-12-31

- DEV-392: Make legacy migration repeatable and reversible (`docs/archive/specs/spec-DEV-392-make-legacy-migration-repeatable-and-reversible.md`)
- DEV-393: Read legacy criteria and convert IDs without losing evidence (`docs/archive/specs/spec-DEV-393-read-legacy-criteria-and-convert-ids-without-losing-evidence.md`)
- DEV-394: Repair tracked docs casing and verified obsolete hooks (`docs/archive/specs/spec-DEV-394-repair-tracked-docs-casing-and-verified-obsolete-hooks.md`)
- DEV-395: Check updates and migrate projects automatically with opt-outs (`docs/archive/specs/spec-DEV-395-check-updates-and-migrate-projects-automatically-with-opt-ou.md`)

## 0.1.0 - 2026-12-31

- DEV-381: Explain graph confidence and freshness in one result (`docs/archive/specs/spec-DEV-381-explain-graph-confidence-and-freshness-in-one-result.md`)
- DEV-382: Measure graph performance at multiple scales (`docs/archive/specs/spec-DEV-382-measure-graph-performance-at-multiple-scales.md`)
- DEV-383: Verify AI delivery from evidence (`docs/archive/specs/spec-DEV-383-verify-ai-delivery-from-evidence.md`)
- DEV-384: Run command and native providers under one privacy policy (`docs/archive/specs/spec-DEV-384-run-command-and-native-providers-under-one-privacy-policy.md`)
- DEV-385: Choose eligible agents within hard limits (`docs/archive/specs/spec-DEV-385-choose-eligible-agents-within-hard-limits.md`)
- DEV-388: Control automation scope and checkpoints (`docs/archive/specs/spec-DEV-388-control-automation-scope-and-checkpoints.md`)
- DEV-386: Show graph trust across developer tools (`docs/archive/specs/spec-DEV-386-show-graph-trust-across-developer-tools.md`)
- DEV-387: Connect policy routing to isolated agent runs (`docs/archive/specs/spec-DEV-387-connect-policy-routing-to-isolated-agent-runs.md`)
- DEV-389: Run approved work until release or backlog completion (`docs/archive/specs/spec-DEV-389-run-approved-work-until-release-or-backlog-completion.md`)
- DEV-390: Qualify the verified delivery release (`docs/archive/specs/spec-DEV-390-qualify-the-verified-delivery-release.md`)
- DEV-391: Accept Windows command patch line endings before checking owned files (`docs/archive/specs/spec-DEV-391-accept-windows-command-patch-line-endings-before-checking-ow.md`)

## 0.0.11 - 2026-12-31

- DEV-380: The performance check measures a slower function up to four more times and fails only when it is over the threshold every time, so timing noise no longer turns a pull request red. The threshold itself is unchanged (`docs/archive/specs/spec-DEV-380-confirm-a-slowdown-before-the-performance-check-fails.md`)

## 0.0.10 - 2026-12-31

- DEV-379: Onboarding an existing project is more accurate. Story ids with a letter (`DEV-005a`) and older `# Spec — DEV-002:` headings are read, and examples in `docs/legacy` and `fixtures` no longer count as stories. `onboard` reports new, changed and removed setup files, can put them back, and lists what needs attention. Readiness fails on specs it cannot read, `doctor` finds a `Docs/` folder that Linux would miss, and `ci review` prints its findings. **Changed default:** `install.sh` and `install.ps1` install the newest release after checking its SHA-256; `--main` (`-Main`) installs the `main` branch as before (`docs/archive/specs/spec-DEV-379-trustworthy-onboarding-and-story-parsing-on-existing-project.md`)

## 0.0.9 - 2026-12-31

- DEV-374: Batch symbol, dependency and telemetry queries while keeping each read on a single graph snapshot. (`docs/archive/specs/spec-DEV-374-batch-graph-and-telemetry-lookups.md`)
- DEV-375: Check plugin versions, release assets and successful main CI on the exact tagged commit. Report work delivered earlier than its target version. (`docs/archive/specs/spec-DEV-375-release-evidence-and-distribution-consistency.md`)
- DEV-376: Split CLI registration into domain modules without changing command names, help or argument contracts. Test the installed wheel and isolate graph fixtures. (`docs/archive/specs/spec-DEV-376-cli-compatibility-and-modular-registration.md`)
- DEV-377: Separate MCP transport, registry and domain handlers while preserving tool schemas, response conventions and error signaling. (`docs/archive/specs/spec-DEV-377-modular-mcp-and-interface-parity.md`)

## 0.0.8 - 2026-12-31

- DEV-359: Release accounting only. Bounded queue workers, iteration validation and deterministic graph paths already shipped in v0.0.7 (3212a7a). The original plan targeted 0.0.8.
- DEV-366: Atomic indexing and parser recovery (`docs/archive/specs/spec-DEV-366-atomic-indexing-and-parser-recovery.md`)
- DEV-367: Trustworthy benchmark comparisons (`docs/archive/specs/spec-DEV-367-trustworthy-benchmark-comparisons.md`)
- DEV-368: Accurate caller counts and editor risk (`docs/archive/specs/spec-DEV-368-accurate-caller-counts-and-editor-risk.md`)
- DEV-369: Bounded queue retries and fairness (`docs/archive/specs/spec-DEV-369-bounded-queue-retries-and-fairness.md`)
- DEV-370: Recoverable story and version shipping (`docs/archive/specs/spec-DEV-370-recoverable-story-and-version-shipping.md`)
- DEV-371: Three-way release membership merges (`docs/archive/specs/spec-DEV-371-three-way-release-membership-merges.md`)
- DEV-372: Explicit MCP tool failure results (`docs/archive/specs/spec-DEV-372-explicit-mcp-tool-failure-results.md`)
- DEV-373: Editor telemetry and scoped Studio recovery (`docs/archive/specs/spec-DEV-373-editor-telemetry-and-scoped-studio-recovery.md`)

## 0.0.7 - 2026-12-31

- DEV-342: The spec drift gate treats `.rs` and `.swift` files as code that needs an owning spec, and counts Rust tests (including inline `#[cfg(test)]` modules) and Swift tests (XCTest and `@Test`) as proof. Only citations inside test code count. Failed tests in `cargo nextest` and `swift test` JUnit reports fail the criteria they prove. **Changed behavior:** Rust and Swift projects that use specs now see blocks for files no spec owns; exempt folders in `docs/spec-drift.json`; see `docs/spec-drift.md` (`docs/archive/specs/spec-DEV-342-rust-and-swift-in-the-spec-drift-gate.md`)
- DEV-343: Every story and its tasks belong to a planned version. Setup asks which version comes first and saves the numbering rule in the constitution, `spec new` picks the version that fits a fix, feature or breaking change, `agtoosa release` shows and changes the plan, and `agtoosa ship <version>` closes a version once its stories are done. Nothing changes until a rule is set; see `docs/release-planning.md` (`docs/archive/specs/spec-DEV-343-every-story-belongs-to-a-release-version.md`)
- DEV-344: `agtoosa offboard` lists everything setup added to a project, removes it after your yes and keeps a backup in `~/.agtoosa/removed/`. **Changed default:** `onboard`, `setup`, `agent-init`, `autopilot`, Studio and `scan --adopt` no longer add `pre-commit` and `pre-push` hooks unasked; answer the question, pass `--git-hooks`, or run `agtoosa guard --install-hooks`. Hooks already in place stay (`docs/archive/specs/spec-DEV-344-remove-a-whole-agtoosa-setup-with-one-command.md`)
- DEV-345: `agtoosa graph build` now reads classes, functions and imports from Ruby, PHP and Scala files through their grammars. DEV-320 added the extraction but indexing never called it. PHP and Scala need `agtoosa[grammars]`; the next build re-reads every file once. (`docs/archive/specs/spec-DEV-345-ruby-php-and-scala-files-are-indexed-through-their-grammars.md`)
- DEV-346: Messages about optional extras print a command that works for your install (uv, pipx or pip, from GitHub). They used to name a PyPI package that Agtoosa does not publish. `agtoosa update` now keeps the extras you installed.
- DEV-347: `agtoosa graph build` and `agtoosa onboard` show the current step, how far it is, the time left in that step once the pace is measured, and how long the build took. In CI, a pipe or an agent, a build longer than 10 seconds adds one plain line to stderr every 10 seconds (`docs/archive/specs/spec-DEV-347-graph-build-shows-its-progress.md`)
- DEV-348: `agtoosa graph build` is much faster on a large project. Linking calls looks only at symbols with the called name instead of every symbol. On the pandas package (1,365 files) that step went from 161 to 5 seconds and a clean build from 200 to 38, with the same links; small projects gain little (`docs/archive/specs/spec-DEV-348-linking-calls-stays-fast-on-a-large-project.md`)
- DEV-337: **Changed default:** `agtoosa update` installs the newest GitHub release after checking its SHA-256, instead of the newest commit on `main`; `--allow-unverified` and `--accept-breaking` lift two of its refusals. `agtoosa setup transaction status|recover` lists setup runs and puts the files back, `agtoosa setup --only <part> --clean` reinstalls one part, `agtoosa next --hint` names the next command on one line, and `agtoosa live-status --line` fits a shell prompt (`docs/archive/specs/spec-DEV-337-legacy-parity-generator-cli-options.md`)
- DEV-334: `agtoosa review --cross-model` prints a redacted review prompt for a second model and records its reply without changing the verdict, `agtoosa roles specialists` lists eight specialist lanes with their commands, and `agtoosa ship all --readiness` checks the whole project before a launch (`ship --readiness` without a story now does this instead of failing). `docs/guides/` has five new pages (`docs/archive/specs/spec-DEV-334-legacy-parity-missing-workflow-guides.md`)
- DEV-333: The five official packs (`api`, `infra`, `react`, `security`, `web`) now come with a worked example, a compatibility note, a maintenance policy and a manifest. New packs: `ext-ml-pipeline`, `ext-react-native` and the preset `preset-fullstack-ml`. `agtoosa registry validate` checks every pack, or a folder of your own, for missing or extra files, a bad version, unsafe paths and credentials (`docs/archive/specs/spec-DEV-333-legacy-parity-full-official-packs-and-pack-validation.md`)
- DEV-325: `install.sh --ref v0.0.6` and `install.ps1 -Ref v0.0.6` install one exact release after checking its SHA-256, and refuse an unknown release or a missing or different checksum without touching the installed copy. `--dry-run` (`-DryRun`) only shows the plan. `bootstrap.sh` and `bootstrap.ps1` pass the version on instead of ignoring it. On Windows, the graph now stores paths with `/`, text is always read and written as UTF-8, test commands may contain `C:\` paths, and checking whether a process runs no longer sends it Ctrl+C; run `agtoosa graph build` once there. The full test suite now runs on Windows. See `docs/install.md`.
- DEV-335: Every JSON file Agtoosa exchanges with another tool or agent now has a published schema inside the package. A handoff capsule, context pack, baseline, drift report or interchange file is checked before it is written, and nothing is written when it does not match. `agtoosa contracts check [file]` checks any of them and refuses files over 5 MB or 64 levels deep; see `docs/contracts.md` (`docs/archive/specs/spec-DEV-335-legacy-parity-published-contract-schemas-and-scenario-corpus.md`)
- DEV-339: Each release also carries the demo GIF with its checksum, and stops if it is missing. The Homebrew formula is not written when a checksum is missing, and a macOS check installs the committed formula with `brew`. The README links the legacy project.
- DEV-336: New proof commands. `agtoosa capsule pack|return|verify` hands a story to another agent and refuses a changed capsule or an out-of-scope result, `agtoosa scenario run|verify` checks that a workspace follows the AgToosa workflow, `agtoosa proof verify` finds evidence whose files changed, `agtoosa drift assess --provider git-inventory` ignores build output, and `agtoosa product-truth check` finds claims whose code moved on; see `docs/proof-commands.md` (`docs/archive/specs/spec-DEV-336-legacy-parity-capsules-scenarios-proof-graph-drift-and-produ.md`)
- DEV-340: A spec can split its work into packages, and `agtoosa plan check-parallel` shows which ones can be built at the same time. `agtoosa lane create` opens one worktree per package of the next wave with a handoff file, and `agtoosa lane merge` now checks each one (owned files, its own test, `ci review --strict`) before your branch moves. **Changed:** `lane merge` used to merge without checks, and it now needs a verification command. `build --dispatch` on a story with several packages falls back to one task at a time, with exit code 0, when the tree has uncommitted changes, worktrees are missing or no agent is configured. The Master-Plan queue has a `Parallel` column (`docs/archive/specs/spec-DEV-340-safe-parallel-ai-build-orchestration.md`)
- DEV-338: `agtoosa maintainer` looks after a GitHub repository. `labels` compares its labels with `docs/github-labels.json`, `surface-audit` compares its settings with `docs/github-surface-manifest.json`, `branches` lists merged branches, and `readiness` runs the launch checklist. Nothing is changed without `--apply`, and labels are never deleted (`docs/archive/specs/spec-DEV-338-legacy-parity-repository-maintenance-commands.md`)
- DEV-350: On Windows, commands queued at the same moment are all kept, packages built side by side can both save their state, and a graph refresh no longer fails because another thread has just used the same lock or file.
- DEV-349: Setup now installs five slash commands: `/ag`, `/ag-plan`, `/ag-build`, `/ag-ship` and `/ag-status`. `/ag next` replaces `/ag-next`. `agtoosa skill install --workflows --advanced` adds six more, and `agtoosa skill remove --advanced` removes them. `/ag-next`, `/agtoosa-spec` and the `/agi-*` commands are gone; running setup again deletes their old copies but keeps files you wrote. The guides now match the code, and tests keep the command tables right (`docs/archive/specs/spec-DEV-349-five-everyday-slash-commands-and-docs-that-match-the-code.md`)
- DEV-355: `scenario run` and `scenario verify` fail when every check was skipped. `proof verify` reports file integrity, run results and criterion coverage separately, and `--strict` also needs a passing run for every criterion. `capsule return` refuses a result when the story's requirements changed after packing (`docs/archive/specs/spec-DEV-355-trust-scenario-proof-and-capsule-verdicts.md`)
- DEV-357: The run queue no longer restarts a long job that is still running, ignores a late result from a replaced worker, and with `agtoosa -C <folder> queue run` runs commands in that folder (`docs/archive/specs/spec-DEV-357-prevent-duplicate-queue-recovery-and-honor-the-workspace.md`)
- DEV-356: `agtoosa ci benchmark --strict` fails when a measurement failed or none was valid, and reports unsupported targets separately. Failed and unsupported results never replace a saved baseline (`docs/archive/specs/spec-DEV-356-keep-invalid-benchmarks-out-of-ci-passes-and-baselines.md`)
- DEV-358: `agtoosa spec new` never reuses a story number found in a spec, the archive, the Master-Plan or a branch name. `docs/evidence-recovery.md` explains how to refresh evidence whose files changed (`docs/archive/specs/spec-DEV-358-prevent-story-id-reuse-and-restore-release-evidence.md`)
- DEV-364: The editor's prune and cycle quick fixes appear and work, and its drift panel shows the findings of a blocked review; it used to say "Zero architectural drift". `agtoosa refactor dead-code --only PATH:NAME` removes or previews one symbol. `agtoosa refactor decouple` takes seconds on a large project instead of minutes (`docs/archive/specs/spec-DEV-364-editor-refactor-actions-work-and-cycle-blueprints-are-fast.md`)
- DEV-363: `agtoosa ci benchmark --strict` passes with the verdict `NOT_APPLICABLE` when a pull request changes no measurable Python source, such as documents or tests only. It used to time 15 unrelated functions and fail as inconclusive (`docs/archive/specs/spec-DEV-363-the-benchmark-check-passes-when-no-measurable-code-changed.md`)
- DEV-353: `agtoosa merge-driver install` makes git merge `CHANGELOG.md` and `docs/Master-Plan.md` by story, so parallel stories no longer conflict there. A GitHub workflow uses it to merge main into each open pull request, and leaves those with other conflicts alone (`docs/archive/specs/spec-DEV-353-parallel-stories-merge-without-plan-conflicts.md`)
- DEV-361: `agtoosa capsule return` and `agtoosa import check|run` refuse a result whose changed files are absolute, contain `..` or a backslash, or start with a drive letter. Files inside `.git/` or `.agtoosa/` are always out of scope (`docs/archive/specs/spec-DEV-361-refuse-unsafe-file-names-in-a-capsule-result.md`)
- DEV-365: `agtoosa merge-driver` also merges `docs/plan/plan.json`, so two new stories no longer conflict or get mixed together there. The workflow that takes main into open pull requests authors its merge as the branch author, so a squash adds no bot co-author (`docs/archive/specs/spec-DEV-365-the-plan-file-merges-by-story-and-update-merges-credit-no-bo.md`)
- DEV-351: Windows: the full suite passes (`docs/archive/specs/spec-DEV-351-windows-the-full-suite-passes.md`)

## 0.0.6 - 2026-12-30

Sixth GitHub-hosted release. Assets are attached to the GitHub Release only.

- DEV-320: Leiden refinement for communities (connected, Q never drops), weakest-hop path confidence in `agtoosa graph path --json`, `mixes_in` edges (Python, Ruby, JS), and optional grammars for C, Ruby, PHP and Scala beside Go, Rust, Java, Kotlin, C++ and C# (`docs/archive/specs/spec-DEV-320-graph-analysis-depth-leiden-communities-path-confidence-mixi.md`)
- DEV-321: video (.mp4/.mov/.webm/.mkv via local ffmpeg) and .m4a/.flac/.ogg audio transcription, 2 GB media limit, keyframe sections and an MCP caption round-trip stored as INFERRED with redaction (`docs/archive/specs/spec-DEV-321-media-and-visual-inputs-audio-video-and-image-ingest.md`)
- DEV-322: `agtoosa graph export --bundle` writes `agtoosa-out/` (offline graph.html, AGTOOSA_REPORT.md with surprising links and suggested questions, schema-checked graph.json) (`docs/archive/specs/spec-DEV-322-portable-graph-outputs-agtoosa-out-bundle-with-versioned-jso.md`)
- DEV-323: `agtoosa install`/`uninstall` (per user or `--project`) for 8 more assistants, generated plugin manifests, a pre-commit hook and a non-root container image (`docs/archive/specs/spec-DEV-323-wider-distribution-plugin-manifests-project-installs-contain.md`)
- DEV-324: `agtoosa benchmark retrieval` on LoCoMo and LongMemEval-S with a generated, drift-checked `BENCHMARKS.md`, plus governance docs and 5 README translations (`docs/archive/specs/spec-DEV-324-public-proof-reproducible-retrieval-benchmarks-and-governanc.md`)
- DEV-311: Specs no longer need a signed approval before they are built or shipped. **This changes the default for every project:** an agent can now plan, build and ship a story no person signed. Set `approvals.require_signature: true` in `.agtoosa/policy.yml` to keep the old rule. Tests, recorded evidence and the architecture gate still apply, a forged approval still stops the work, and deploying still needs a person.
- DEV-310: `/ag-status` opens with the Master-Plan, `/ag-next` always names a real step, and every slash command was checked against the real command line. `agtoosa graph build` now links each story to its code and tests, and the commands use those links. False dependency loops no longer stop `plan check` or the weekday digest, and `agtoosa audit` flags only this project's own busiest code (`docs/archive/specs/spec-DEV-310-slash-commands-that-do-what-they-say.md`)
- Release checksums: the Windows `.sha256` file now ends lines the same way as the others, so `shasum -c` reads it on macOS and Linux. The one attached to 0.0.5 has the right hash but fails that command.
- DEV-170: Agtoosa is distributed on GitHub Releases only. Extension marketplace publishing is dropped, as PyPI was; the `.vsix` stays a download and the unused marketplace workflow is removed (`docs/specs/spec-DEV-170-distribution-standalone-binaries-on-github-releases.md`)
- DEV-308: Drift gate counts a spec archived in the same change (`docs/archive/specs/spec-DEV-308-drift-gate-counts-a-spec-archived-in-the-same-change.md`)

Fixes from running 0.0.5 on an existing project with the older AgToosa layout.

- `agtoosa scan --serve` opens on the graph and hides Home, Specs, Plan and Agents, which a scan has no data for. It used to open on "Studio could not load this screen".
- Studio builds its page once, in the background, and keeps it until the graph, an indexed file or a Studio asset changes. A large project shows "Preparing Studio…" instead of a blank tab, and a reload no longer rebuilds the page.
- A call such as `row.get()` is no longer linked to a project function that merely shares a built-in method's name; it is listed as a possible match. Production code is never linked to a definition that exists only in a test file.
- `next` and Studio show open stories from an older Master-Plan (`Active Cycle` and `Backlog` tables) instead of "No stories yet", and point to `agtoosa migrate legacy`. A finished status is recognised behind any leading mark, such as "🏁 Shipped".
- `graph impact`: when several symbols share a name, the most used one is chosen, and the output lists the others with their exact ids.
- `query` keeps a quarter of the budget for the best matches, so many small helpers no longer push out the main function.
- `audit` flags only code symbols with far more dependencies than their peers. Docs, tests and whole files no longer count.
- `onboard` replaces the managed rules block of an AgToosa v0.x install and keeps everything outside its markers.
- The internal `/agi-*` skills are installed only in the Agtoosa repository.
- `migrate legacy` no longer moves the skills that the current version installs.
- Studio shows the installed version and the last review verdict instead of a fixed "Production Ready • v1.0.0".
- DEV-309: An existing project with the older layout works after onboarding (`docs/archive/specs/spec-DEV-309-an-existing-project-with-the-older-layout-works.md`)
- DEV-272: Raise verified code-unit ratio to the 80 percent target with direct test proof (`docs/archive/specs/spec-DEV-272-raise-verified-code-unit-ratio-to-the-80-percent-target-with.md`)
- DEV-275: Pinned paired evaluation and release evidence ledger (EPIC-002 DEV-069 plan) (`docs/archive/specs/spec-DEV-275-paired-evaluation-evidence-ledger.md`)
- DEV-316: Planning interviews you and builds on each answer (`docs/archive/specs/spec-DEV-316-planning-interviews-you-and-builds-on-each-answer.md`)
- DEV-317: CI gate reviews the files the pull request changed (`docs/archive/specs/spec-DEV-317-ci-gate-reviews-the-files-the-pull-request-changed.md`)
- DEV-312: Refactor deletes only the symbol it was asked to delete (`docs/archive/specs/spec-DEV-312-refactor-deletes-only-the-symbol-it-was-asked-to-delete.md`)
- DEV-313: Every refactor keeps its own backup (`docs/archive/specs/spec-DEV-313-every-refactor-keeps-its-own-backup.md`)
- DEV-314: The GitHub Action works in any repository (`docs/archive/specs/spec-DEV-314-the-github-action-works-in-any-repository.md`)
- DEV-315: One bad request cannot stop the MCP server (`docs/archive/specs/spec-DEV-315-one-bad-request-cannot-stop-the-mcp-server.md`)
- DEV-318: Slash commands installed for every AI tool in the project (`docs/archive/specs/spec-DEV-318-slash-commands-installed-for-every-ai-tool-in-the-project.md`)
- DEV-319: Direct tests for sync_safely, require_human and open_store (`docs/archive/specs/spec-DEV-319-direct-tests-for-sync-safely-require-human-and-open-store.md`)
- DEV-341: Studio opens quickly, scans show only the graph, and built-in calls are not mislinked (`docs/archive/specs/spec-DEV-341-studio-opens-quickly-and-built-in-calls-are-not-mislinked.md`)

## 0.0.5 - 2026-12-23

Fifth GitHub-hosted release. PyPI and extension marketplace publishing stay off; assets are attached to the GitHub Release only.

- Release and verify gates: the cited-file check reads only the latest run of each criterion, so running it again clears a stale citation.
- DEV-290: six commands up front (`onboard`, `spec`, `next`, `query`, `status`, `ship`). `agtoosa` alone prints where the project stands, `agtoosa help all` lists the rest, and no command was removed. `--explain` shows how `query`, `next` and `status` reach their answers.
- DEV-290: the MCP server lists eight everyday tools, including a new next-work-order tool. `agtoosa mcp --all-tools` lists all of them, and a hidden tool still runs when called by name.
- DEV-291: Studio opens on Home and has Specs, Plan and Agents screens. Approve and Run work only from the one-time link printed when a person starts `agtoosa graph view --serve` at a terminal; otherwise the page is view-only. Studio never offers merge, release or deploy.
Security and correctness fixes from a codebase review.

- DEV-300: `agtoosa version` and both installers name other AgToosa copies on PATH and broken pipx installs, with the command that removes each; nothing is removed for you. `Formula/agtoosa.rb` now names the 0.0.4 release with its real checksums.
- Studio: refuses cross-origin requests and unknown `Host` headers, requires `Content-Type: application/json` for changes, and accepts changes only from this machine. A forwarded or tunnelled address under another host name is now refused.
- DEV-295: Studio changes need the link `graph view --serve` prints, which carries a new token each launch. Opened without it, Studio browses the graph only. Scripts that call the `POST` endpoints must send the token in `X-Agtoosa-Token`.
- Refactor: patches and rollbacks can no longer reach outside the workspace or into `.git/` and `.agtoosa/`.
- Studio: fixed the script error that stopped the tabs from working, and escaped repository text in every view.
- Federation: `sync` no longer removes the workspace's own graph. Federated nodes are stored under `repo:<name>:` and stay out of symbol resolution and the workspace gate. Run `agtoosa graph build --clean`, then sync again, to repair a graph that was already affected.
- Git hooks: existing hooks are kept, and the gate hooks rebuild the graph before checking. Re-run `agtoosa guard --install-hooks` to update installed hooks.
- Architecture gate: checks imports between files (layer violations and import cycles), and blocks on a stale or missing graph, an unparsed file or a check that crashes. Projects that used to pass may now be blocked.

- DEV-286: `agtoosa query` ranks in linear time (a query stopped after 57 seconds now takes about 1 second) and selects through one optimizer shared with `context compile` and the MCP context tools. On 40 held-out past commits, packs of 1,500 tokens contain 47 of 107 changed files, up from 2.
- DEV-286: `context compile`, `context explain` and `agtoosa_get_task_context` take a token budget (default 1,500) for the whole pack, and each pack states how close its coverage score is to the best possible. `agtoosa_submodular_context` returns `certified_ratio` instead of `approximation_ratio`, and `selected` is now a list of node ids.
- DEV-287: Graph that keeps itself current (`docs/archive/specs/spec-DEV-287-graph-that-keeps-itself-current.md`)
- DEV-288: Plan that maintains itself, with a forecast (`docs/archive/specs/spec-DEV-288-plan-that-maintains-itself-with-a-forecast.md`)
- DEV-289: One work order per step, through to a ready branch (`docs/archive/specs/spec-DEV-289-one-work-order-per-step-through-to-a-ready-branch.md`)
- DEV-276: Gold corpora with development and held-out partitions (EPIC-002 DEV-064 remainder) (`docs/archive/specs/spec-DEV-276-gold-corpora-dev-held-out-partitions.md`)
- DEV-281: Agent run orchestration from specs (`docs/archive/specs/spec-DEV-281-agent-run-orchestration.md`)
- DEV-292: Close critical Studio, gate and federation gaps (`docs/archive/specs/spec-DEV-292-close-critical-studio-gate-and-federation-gaps.md`)
- DEV-293: ag-ship releases and merges without asking (`docs/archive/specs/spec-DEV-293-ag-ship-merges-without-asking.md`)
- DEV-294: Recover an interrupted dispatch (`docs/archive/specs/spec-DEV-294-recover-interrupted-dispatch.md`)
- DEV-296: Handoff notes and agent fallback (`docs/archive/specs/spec-DEV-296-handoff-notes-and-agent-fallback.md`)
- DEV-297: Studio view of agent runs (`docs/archive/specs/spec-DEV-297-studio-runs-view.md`)
- DEV-298: Guard allows Claude memory and scratch writes (`docs/archive/specs/spec-DEV-298-guard-allows-claude-memory-and-scratch-writes.md`)
- DEV-299: Onboarding says what it changed and what is left (`docs/archive/specs/spec-DEV-299-onboarding-says-what-it-changed-and-what-is-left.md`)
- DEV-301: Swift support: structure and owner-safe calls (`docs/archive/specs/spec-DEV-301-swift-support-structure-and-owner-safe-calls.md`)
- DEV-302: Plan health counts finished stories left in the queue (`docs/archive/specs/spec-DEV-302-plan-health-counts-finished-stories-left-in-the-queue.md`)
- DEV-303: ag-sync keeps GitHub issues matching the Master-Plan (`docs/archive/specs/spec-DEV-303-ag-sync-keeps-github-issues-matching-the-master-plan.md`)
- DEV-304: Agent instructions and memory that stay correct (`docs/archive/specs/spec-DEV-304-agent-instructions-and-memory.md`)
- DEV-305: New specs show the linked code and tests (`docs/archive/specs/spec-DEV-305-new-specs-show-the-linked-code-and-tests.md`)
- DEV-306: Explainer video source has an owner (`docs/archive/specs/spec-DEV-306-explainer-video-source-has-an-owner.md`)
- DEV-307: Release check reads the latest evidence run (`docs/archive/specs/spec-DEV-307-release-check-reads-the-latest-evidence-run.md`)

## 0.0.4 - 2026-12-23

Fourth GitHub-hosted release. PyPI and extension marketplace publishing stay off; assets are attached to the GitHub Release only.

- DEV-278: unified project knowledge graph.
- DEV-279: spec-to-code drift gate (`agtoosa spec drift`).
- DEV-280: agentic project manager.
- DEV-282: measured context benchmark, feedback re-ranker, edit guard and claim ledger.
- DEV-283: `agtoosa scan` for repositories you do not own.
- DEV-284: safe scanning of untrusted repositories.
- DEV-285: scan baselines, fleet scans, scheduled rescan and shareable reports.
- New README header, explainer video, issue and PR templates and security policy.
- `install.sh --onboard` and `install.ps1 -Onboard`: one-line install plus `agtoosa onboard` for the current repo; README leads with the one-liners.

## 0.0.3 - 2026-12-21

Third GitHub-hosted release. PyPI and extension marketplace publishing stay off; assets are attached to the GitHub Release only.

- `agtoosa onboard`: one-command setup for a new or existing repo. Creates missing context files, installs agent guardrails, workflow skills and git hooks, adds the agtoosa MCP server to `.mcp.json`, and builds `.agtoosa/graph.db`. Re-runnable and non-destructive; skip steps with `--no-git-hooks`, `--no-mcp` or `--no-graph`.
- Installer scripts (`install.sh`, `install.ps1`) point new users at `agtoosa onboard`; the README documents the one-line install and new-repo setup.
- DEV-271: Add acceptance criteria to EPIC-002 so traceability reports full proof (`docs/archive/specs/spec-DEV-271-add-acceptance-criteria-to-epic-002-so-traceability-reports-.md`)
- DEV-273: Trusted, current answers (EPIC-002 DEV-068 remainder) (`docs/archive/specs/spec-DEV-273-trusted-current-answers.md`)
- DEV-274: Complete content coverage: PDF, image, audio and manual-record preservation (EPIC-002 DEV-067/066 remainder) (`docs/archive/specs/spec-DEV-274-complete-content-coverage.md`)
- DEV-277: One-command onboarding for a new or existing repository (`docs/specs/spec-DEV-277-one-command-new-repo-onboarding.md`)

## 0.0.2 - 2026-12-21

Second GitHub-hosted release. PyPI and extension marketplace publishing stay off; assets are attached to the GitHub Release only.

- DEV-271 to DEV-274 — spec drift fixes, verified code-unit coverage (80%), trusted answers and content coverage.
- DEV-275 — offline evidence tooling, frozen cohort, paired node/edge runs and release ledger.

## 0.0.1 - 2026-12-19

First GitHub-hosted release: wheel and sdist, macOS/Linux/Windows standalone binaries, VS Code/Cursor VSIX, checksums and a Homebrew formula attached to the GitHub Release. PyPI publishing is optional and off by default.

- DEV-060: Zero-Friction Autopilot Governance (`docs/archive/specs/spec-DEV-060-zero-friction-autopilot-governance.md`)
- DEV-262: Master-Plan truth and legacy design reference (`docs/archive/specs/spec-DEV-262-master-plan-truth-and-legacy-design-reference.md`)
- DEV-263: Legacy ID migration ledger and missing story records (`docs/archive/specs/spec-DEV-263-legacy-id-migration-ledger-and-missing-story-records.md`)
- DEV-264: Pin and correct legacy design citations across ported specs (`docs/archive/specs/spec-DEV-264-pin-and-correct-legacy-design-citations-across-ported-specs.md`)
- DEV-267: Align spec authoring and parsing with SPEC-FORMAT and the Master-Plan queue (`docs/archive/specs/spec-DEV-267-align-spec-authoring-and-parsing-with-spec-format-and-the-ma.md`)
- DEV-265: Reconcile dropped legacy acceptance criteria in DEV-180 to DEV-196 (`docs/archive/specs/spec-DEV-265-reconcile-dropped-legacy-acceptance-criteria-in-dev-180-to-d.md`)
- DEV-266: Fix agtoosa migrate legacy for the real legacy project layout (`docs/archive/specs/spec-DEV-266-fix-agtoosa-migrate-legacy-for-the-real-legacy-project-layou.md`)
- DEV-268: Align agtoosa next with DEV-225 tributary and approval scope (`docs/archive/specs/spec-DEV-268-align-agtoosa-next-with-dev-225-tributary-and-approval-scope.md`)
- DEV-269: Connect documented installer scripts so health reports zero isolated nodes (`docs/archive/specs/spec-DEV-269-connect-documented-installer-scripts-so-health-reports-zero-.md`)
- DEV-270: Resolve scoped test calls and imports into verifies proofs (`docs/archive/specs/spec-DEV-270-resolve-scoped-test-calls-and-imports-into-verifies-proofs.md`)
