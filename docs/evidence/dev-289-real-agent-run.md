# DEV-289 AC-9: real coding agent run

Date: 2026-12-23

One small temporary-repository story, **DEV-950: Add two numbers**, was completed with the real
OpenCode CLI (`opencode v2.5.1`, model `deepseek-v4.1-flash-fast`) through `agtoosa next auto`.

| Field | Result |
|---|---|
| Result | **passed** (1 attempt, tests and strict architecture gate passed) |
| Model tokens | **675** |
| Duration | **3.3 s** |
| Changed files | `app.py` |
| Pack files | `app.py`, `docs/specs/spec-DEV-950-add-two-numbers.md` |
| Pack hit share | **1.0** (1 of 1 changed file was in the pack) |
| Task ticked | Task 1.1 on `agtoosa/story/DEV-950` |
| Run id | `DEV-950-WP-1-20261223210428017071` |

The story was approved (`made_by: terminal`), configured with the safe OpenCode dispatch preset
(`opencode run --standalone`), and dispatched with
`agtoosa next auto --story DEV-950 --json`. The agent changed `app.py` from
`raise NotImplementedError` to `return a + b`. The test command
`python3 -c "import app; assert app.add(2, 3) == 5"` and `agtoosa review --strict` passed in the
run worktree and again on the story branch. `next auto` wrote the draft PR text and stopped at
`agtoosa/story/DEV-950`; it did not push, merge into the checked-out branch, release or deploy.

Full structured evidence is in [dev-289-real-agent-run.json](dev-289-real-agent-run.json).
