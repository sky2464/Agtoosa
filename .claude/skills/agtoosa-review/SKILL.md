---
name: agtoosa-review
description: Check a change against architecture rules before committing: cycles, layer boundaries, CI gate, PR review.
---

<!-- agtoosa-managed-skill -->
# Review a change

1. `agtoosa graph build` so the graph matches the working tree.
2. `agtoosa review` for cycles and layer-boundary violations. Do not commit if it fails.
3. `agtoosa guard` for the pre-push drift check.
4. `agtoosa ci check` to run the same gate CI runs.
5. `agtoosa ci pr-bot` for a blast-radius review of a pull request.

Report each failure with the rule it broke and the files involved. Fix the cause, not the check.
