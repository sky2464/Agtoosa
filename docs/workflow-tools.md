# Workflow tools

- `agtoosa hello [--pick NAME]` (DEV-180): greeting, known projects, at most two next steps. See [voice](voice.md).
- `agtoosa budget first-start|slice DEV-n [--json]` (DEV-181): context within a token budget (estimates, chars/4). Configure with `.agtoosa/budget.json` `{"first_start": 1500, "slice": 6000}`.
- `agtoosa roles list|route JOB` (DEV-182): `.agtoosa/roles.json` `{"models": {"fast": "...", "standard": "...", "deep": "..."}, "roles": {"auditor": {"tier": "deep", "jobs": ["audit"]}}}`.
- `agtoosa workspace adopt [DIR] [--name N] | list | status | propagate [--apply]` (DEV-188): registry in `~/.agtoosa/projects.json` (also used by `hello`).
- `agtoosa checkpoint status|confirm DEV-n [PHASE] [--verifier NAME]` (DEV-261): in a spec, group tasks under `### Phase 1: Name` and add `- **Checkpoint**: what to try | expect: result`. Ship readiness blocks while a checkpoint is unconfirmed or invalidated. Confirmations (verifier, commit, date, phase hash) are in `.agtoosa/checkpoints/`, which agents cannot edit.
- `agtoosa handoff --session [--note "..."]` writes `docs/handoffs/SESSION.md`: the next lifecycle decision from the Master-Plan/specs, active story and open tasks, evidence summary, recent commits, uncommitted files and notes. Notes are redacted and secret-checked through `safe_write`; `--json` prints the path/story/phase summary.
