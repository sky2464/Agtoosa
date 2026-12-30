# DEV-343: Every story belongs to a release version

> **Cycle:** DEV-343  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** feature  
> **Type:** story

---

## Interview

No interview was held: Navid asked for the change directly on 2026-12-30, so this spec has no `Interview: required` line.

### Found without asking

- The request: "update agtoosa logic so the master plan works tight to tight with ag-ship from begining for example a series of specs and tasks and sub tasks could be tight to next versions (release or not released) ... it can ask on onboarding or firsts specs from user and depend on the projects constitution ... also should be smart about it by numbering minor minor or minor major or major".
- Versions existed only as free text in wave headings. `agtoosa ship --release` wrote every story under `## Unreleased`, and nothing checked that a version was complete.
- `docs/constitution.md` is the place for project rules that specs are checked against, but had no rule for versions.

### Assumptions

These were chosen by Claude, not by Navid, and are easy to change later.

- Agtoosa picks a new spec's version and says which and why, instead of asking for each spec.
- Agtoosa's own releases stay on 0.0.x before 1.0; only a breaking change moves to 0.1.0.
- Tasks belong to the version of their spec. Work for two versions is two specs.
- Tagging, pushing and publishing stay with a person.
- Studio does not show versions yet.

## 1. Goal Contract

- Outcome: Every story and its tasks belong to a planned version from the first spec on, the project's constitution decides how versions are numbered, and `agtoosa ship` releases against that plan.
- Success proof: `python -m pytest tests/test_release_plan.py -q` passes, and this repository's Master-Plan lists 0.0.7 with its stories.

## 2. Acceptance Criteria

- **AC-1**: Versions typed as `1.0.0a`, `1.00alpha`, `v1.0.0-alpha` or `1.0.0 prod` are read as one form each and ordered alpha, beta, rc, final. Anything else is refused with an example.
- **AC-2**: A fix raises the last number, a feature the middle one and a breaking change the first. Before 1.0 a breaking change raises the middle number and the project's rule decides what a feature raises.
- **AC-3**: `onboard`, `init` and `release rule` write the first version, the stages and the before-1.0 rule to the constitution. At a terminal, setup asks; otherwise it reports what to ask. Without a rule, specs and shipping behave as before.
- **AC-4**: `spec new` puts the story in the lowest planned version large enough for its change, or plans one, and shows the version and the reason. A requested version that is too small or already released is refused before any file is written.
- **AC-5**: The Master-Plan has a `## Releases` table that lists each version as planned or released with its stories and progress, written from the specs.
- **AC-6**: `agtoosa release` shows versions, stories, gaps and the proposed next version. `release plan` adds a version and moves stories, `release drop` removes only an empty one, and moving a story keeps its signed approval valid.
- **AC-7**: `ship DEV-n --release` writes the changelog line under the story's version, and refuses a story whose version is missing, too small or already released.
- **AC-8**: `ship <version>` refuses and changes nothing while a story of that version is open. Otherwise it dates the changelog, marks the version released, and only prints the tag command.
- **AC-9**: `next` points to a version whose stories are all finished, and plan health and `status plan` show planned versions and stories without a fitting one.
- **AC-10**: The `/ag-plan`, `/ag-ship` and `/ag-status` skills tell the agent to ask for the versioning choice, name the target version and offer the release.

## 3. Tasks

- [x] **Task 1**: Do: read, order and raise version numbers without dependencies. Change only: `agtoosa/core/versioning.py`, `tests/test_release_plan.py`. Leave alone: other core modules. Test: typed forms, order, every step. Done when: `python -m pytest tests/test_release_plan.py -q` passes. (AC-1, AC-2)
- [x] **Task 2**: Do: keep the rule in the constitution, ask for it at setup and write the Releases table. Change only: `agtoosa/workflow/constitution.py`, `agtoosa/workflow/release_plan.py`, `agtoosa/cli/release_cmd.py`, `agtoosa/cli/main.py`, `agtoosa/cli/help_cmd.py`, `agtoosa/cli/onboard_cmd.py`, `agtoosa/cli/intake_cmd.py`. Leave alone: existing principles. Test: flags, answers at a terminal, no answer. Done when: `python -m pytest tests/test_release_plan.py tests/test_onboard.py -q` passes. (AC-3, AC-5, AC-6)
- [x] **Task 3**: Do: give each spec a version when it is written or approved. Change only: `agtoosa/workflow/spec_authoring.py`, `agtoosa/workflow/spec_quality.py`, `agtoosa/security/approvals.py`, `agtoosa/parser/doc_parser.py`, `agtoosa/cli/spec_cmd.py`. Leave alone: the interview gate. Test: fitting, too small and requested versions, a signed spec that moves. Done when: `python -m pytest tests/test_release_plan.py tests/test_spec_authoring.py -q` passes. (AC-4, AC-6)
- [x] **Task 4**: Do: ship stories and whole versions against the plan. Change only: `agtoosa/workflow/ship_phase.py`, `agtoosa/workflow/next_router.py`, `agtoosa/workflow/plan_health.py`, `agtoosa/workflow/plan_overview.py`. Leave alone: tags and publishing. Test: blocked, closed and stray changelog entries. Done when: `python -m pytest tests/test_release_plan.py tests/test_phase_workflow.py -q` passes. (AC-7, AC-8, AC-9)
- [x] **Task 5**: Do: teach the slash commands and docs, and put this repository on the plan. Change only: `agtoosa/workflow/workflow_skills.py`, `docs/release-planning.md`, `docs/Master-Plan.md`, `docs/constitution.md`. Leave alone: the stories' criteria. Test: the installed skills name the commands. Done when: `python -m pytest tests/test_release_plan.py tests/test_slash_commands.py -q` passes. (AC-5, AC-10)

## 4. Dependencies

- None. DEV-337 changes how `agtoosa update` picks a released version to install; it does not read the release plan.

## Approval

- 2026-12-30: approved by Claude (spec 79efff7aa8a5), recorded by an agent
