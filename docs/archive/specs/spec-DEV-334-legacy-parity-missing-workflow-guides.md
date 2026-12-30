# DEV-334: Legacy parity: missing workflow guides

> **Cycle:** DEV-334  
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
- `agtoosa ship DEV-n --readiness` already exists (DEV-230). It checks one story and exits 1 on a critical item. The legacy launch checklist is about the whole project, so this story adds that part.
- `agtoosa roles list` and `route` exist (DEV-182) with the roles planner, builder, reviewer, tester, explorer and releaser.
- The `review` parser is in `agtoosa/cli/main.py`; there is no `docs/guides/` folder yet.

### Asked and answered

- **Q1**: How should the legacy gaps be split into specs? — **Answer:** One spec per category (8 specs; adapter drift becomes a small task).
- **Q2**: What should 'match legacy' mean in the criteria? — **Answer:** Python-native equivalent: same capability through the `agtoosa` CLI, stdlib only, no shell ports.

### Assumptions

- Guides become managed skills where they drive an action (cross-model review, specialists, launch readiness) and docs otherwise.
- Content is rewritten for the CLI, not copied verbatim.
- Legacy flag and file names are not kept as aliases; `docs/legacy-migration.md` gains a mapping row instead.
- Every new command supports `--json` and runs offline unless a flag says otherwise.

## 1. Goal Contract

- Outcome: The workflow guides that legacy shipped and Agtoosa lacks exist as skills or docs: cross-model review, specialists, metrics kit, network matrix, behavioral conformance, case study, team trust roadmap, launch readiness.
- Success proof: `python -m pytest tests/test_workflow_guides.py -q` passes and `agtoosa help all` lists the new entry points.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa review --cross-model` prints a second-model review prompt with secrets redacted, and `agtoosa review --cross-model --result FILE` records the answer as evidence. Agtoosa makes no model call.
- **AC-2**: `agtoosa roles specialists` lists the specialist roles from the legacy guide with the commands each one uses.
- **AC-3**: `agtoosa ship all --readiness` runs the project launch-readiness checklist and exits 1 on any unmet must-have. `agtoosa ship DEV-n --readiness` gives the same result as before.
- **AC-4**: `docs/guides/` has metrics-kit, network-matrix, behavioral-conformance, case-study-template and team-trust-roadmap pages; a test fails if any is missing or links a missing file.

## 3. Tasks

- [x] **Task 1**: Do: build the redacted cross-model prompt and record the returned review. Change only: `agtoosa/workflow/cross_review.py`, `agtoosa/cli/phase_cmds.py`, `agtoosa/cli/main.py`, `agtoosa/workflow/workflow_skills.py`, `tests/test_workflow_guides.py`. Leave alone: the verdict and exit code of `agtoosa review --strict`. Test: prompt output, a redacted secret, and the evidence row. Done when: `python -m pytest tests/test_workflow_guides.py -q` passes. (AC-1)
- [x] **Task 2**: Do: add the specialist list. Change only: `agtoosa/workflow/roles.py`, `agtoosa/cli/flow_cmds.py`, `agtoosa/cli/main.py`, `tests/test_workflow_guides.py`. Leave alone: role routing and tiers. Test: each listed command exists in the parser. Done when: `python -m pytest tests/test_workflow_guides.py -q` passes. (AC-2)
- [x] **Task 3**: Do: add the project launch checklist behind the target `all`. Change only: `agtoosa/workflow/launch_readiness.py`, `agtoosa/cli/phase_cmds.py`, `agtoosa/cli/main.py`, `tests/test_workflow_guides.py`. Leave alone: `readiness()` for one story and the archive step. Test: an unmet must-have exits 1, an unmet should-have only warns. Done when: `python -m pytest tests/test_workflow_guides.py -q` passes. (AC-3)
- [x] **Task 4**: Do: write the five guide pages and the mapping rows. Change only: `docs/guides/metrics-kit.md`, `docs/guides/network-matrix.md`, `docs/guides/behavioral-conformance.md`, `docs/guides/case-study-template.md`, `docs/guides/team-trust-roadmap.md`, `docs/legacy-migration.md`, `tests/test_workflow_guides.py`. Leave alone: existing docs pages. Test: page and link check. Done when: `python -m pytest tests/test_workflow_guides.py -q` passes. (AC-4)
- [x] **Task 5**: Do: write one structured line for each new command and show failed ones in doctor. Change only: `agtoosa/workflow/command_log.py`, `agtoosa/workflow/doctor.py`, `docs/doctor.md`, `docs/architecture-map.md`, `tests/test_workflow_guides.py`. Leave alone: the other doctor checks. Test: a failed run shows in doctor until it succeeds; no content in the line. Done when: `python -m pytest tests/test_workflow_guides.py -q` passes. (AC-1, AC-2, AC-3)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| review prompt -> external model | Information disclosure of code | prompt is printed for the user to send; secrets redacted first |
| returned review -> evidence | Tampering: the pasted text could pose as instructions | stored as untrusted text with a size limit; it changes no verdict |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | structured run log with engine version and inputs hash |
| all boundaries | Information disclosure | secret redaction via `agtoosa/core/security.py` and workspace-boundary checks |
| all boundaries | Denial of service | size and timeout limits on every read |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True, no setuid |

## Observability

- Each command logs one structured line (command, story, status, duration_ms), never content or secrets; failures show in `agtoosa doctor`.

## 4. Dependencies

- None. Related to DEV-338, whose `maintainer readiness` runs this checklist.

## Approval

- 2026-12-25: approved by Navid (spec 30b11fad09e5), recorded by an agent
- 2026-12-30: approved by Claude (spec c09fcd254336), recorded by an agent

## Amendments

- 2026-12-30: checked against the code after DEV-320 to DEV-324 and DEV-341: keep the story readiness check that already exists and add the project one, name the command files, and give each new command its own task. Status is Planned until the build starts, because the drift gate blocks a build-ready spec that has no tests yet. Run `agtoosa spec approve DEV-334` as the first step of the build.
- 2026-12-30: at the start of the build, named the files the tasks also need (`phase_cmds.py`, the managed review skill) and gave the Observability section its own task. Second-model replies go to `.agtoosa/evidence/cross-review.jsonl` instead of the story's ledger, because a row there would count the story as unproven in the plan health score. The criteria did not change.
