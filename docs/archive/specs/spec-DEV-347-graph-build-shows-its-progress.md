# DEV-347: Graph build shows its progress

> **Cycle:** DEV-347  
> **Status:** ✅ Shipped  
> **Target version:** 0.0.7  
> **Change:** feature  
> **Type:** story

---

## Interview

No interview was held: Navid described the problem on 2026-12-30 in the project chat, so this spec has no `Interview: required` line.

### Found without asking

- Navid: "agtoosa graph build could take long time for a big codebase, with no indications of showing the enduser it's doing something or when it finshes etc."
- The build printed one "Building" line and then nothing until the end. Through a pipe even that line arrived only at the end, because the output was buffered.
- `agtoosa onboard` runs the same build and was silent too.
- Reading files and linking calls take most of the time. On copies of this repository's own code, three times the files made linking take almost seven times as long (1.4s to 9.4s), so on a large codebase linking needs its own progress.

### Assumptions

These were chosen by Claude, not by Navid, and are easy to change later.

- Progress goes to stderr, so stdout holds only the result.
- Without a terminal (an agent, CI, a pipe) there is one plain line every 10 seconds, and none for a build shorter than that.
- The time left is for the current step only, from the pace measured in that step. It appears after 3 seconds and 10% of the step. For reading files the pace is measured in bytes, which predicted the time better than the number of files.
- The build itself is not made faster here.

## 1. Goal Contract

- Outcome: While the graph is being built a person sees that it is working, which step it is in, how far that step is and roughly how long the step still takes, and then sees that it finished and how long it took.
- Success proof: `python -m pytest tests/test_index_progress.py -q` passes.

## 2. Acceptance Criteria

- **AC-1**: At a terminal, `agtoosa graph build` and `agtoosa onboard` show one line that is updated in place with the step, its number, a bar, the elapsed time and the count. The elapsed time keeps moving in a step that has nothing to count. The line is removed at the end, and the resulting graph is the same as before.
- **AC-2**: A time left is shown only from the pace measured in the current step, and not before there is enough of it to measure.
- **AC-3**: Without a terminal no line is redrawn: a plain line is added to stderr every 10 seconds, and a shorter build adds none. `agtoosa onboard --json` prints only the report.
- **AC-4**: The finish line says how long the build took. Ctrl+C says the build did not finish and exits with 130. A display that cannot be written to does not stop the build.

## 3. Tasks

- [x] **Task 1**: Do: let the indexer report its step and how far it is. Change only: `agtoosa/parser/__init__.py`, `agtoosa/parser/scanner.py`, `agtoosa/parser/resolver.py`. Leave alone: what is parsed, linked and stored. Test: the steps in order, the same graph with and without progress. Done when: `python -m pytest tests/test_index_progress.py tests/test_symbol_resolution.py tests/test_index_publication.py -q` passes. (AC-1)
- [x] **Task 2**: Do: show the progress in both commands. Change only: `agtoosa/cli/progress.py`, `agtoosa/cli/graph_cmd.py`, `agtoosa/cli/onboard_cmd.py`, `agtoosa/workflow/onboard.py`, `tests/test_index_progress.py`, `tests/test_index_publication.py`. Leave alone: the install hint for missing grammars (DEV-346). Test: terminal, pipe, `--json`, Ctrl+C, a closed stream. Done when: `python -m pytest tests/test_index_progress.py -q` passes. (AC-1, AC-2, AC-3, AC-4)
- [x] **Task 3**: Do: document it. Change only: `docs/power-users.md`, `docs/architecture-map.md`. Leave alone: the README. Test: the documented command exists. Done when: `python -m pytest tests/test_devtools.py -q` passes. (AC-3)

## 4. Dependencies

- None.

## Approval

- 2026-12-30: approved by Claude (spec 5328f48e9f35), recorded by an agent
- 2026-12-30: approved by Claude (spec f288319088cf), recorded by an agent

## Amendments

- 2026-12-30: Task 2 also changes the stub in tests/test_index_publication.py (after approval; needs re-approval)
