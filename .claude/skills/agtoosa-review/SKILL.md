---
name: agtoosa-review
description: "Check a change against architecture rules before committing: cycles, layer boundaries, CI gate, PR review."
---

<!-- agtoosa-managed-skill -->
# Review a change

1. `agtoosa graph build` so the graph matches the working tree.
2. `agtoosa review` for cycles and layer-boundary violations. Do not commit if it fails.
   This reads uncommitted files only.
3. `agtoosa ci review --base-ref origin/main` checks the whole branch: the gate CI runs.
4. `agtoosa guard` for the pre-push drift check.
5. `agtoosa ci pr-bot` for a blast-radius review of the branch.

Report each failure with the rule it broke and the files involved. Fix the cause, not the check.
