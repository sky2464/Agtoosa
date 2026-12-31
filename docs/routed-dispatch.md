# Routing work packages to hybrid agents

Use an **untracked** local `.agtoosa/dispatch.json` in the main checkout.
This offline example expects a local model service; replace the model name and test command.

```json
{
  "providers": {
    "local-writer": {
      "kind": "local", "model": "my-model",
      "profile": {"roles": ["builder", "docs"], "complexity": 2,
                  "identity": "local-team", "max_parallel": 2}
    }
  },
  "privacy": {"mode": "offline"},
  "routing": {
    "limits": {"max_attempts": 4, "max_tokens": 200000, "max_seconds": 1800, "max_spend": 0},
    "attempt_tokens": 32000, "attempt_seconds": 300
  },
  "test_command": "python -m pytest -q"
}
```

Commit an approved spec with exact files in each work package. Run
`agtoosa build DEV-n --dispatch` or `agtoosa next auto --story DEV-n`. Add `--agent local-writer`
to pin one eligible provider, not to bypass a role, privacy or budget check.
An unnamed role means builder. Deep packages require complexity 2; others require 1.
Review roles require an independent author context and are refused here. No exact files
means no hybrid dispatch. Tests and the architecture gate must pass in both the lane
and the integrated story. The checked-out branch is not updated.

Each provider uses the [hybrid adapter fields and privacy rules](hybrid-agents.md).
Commands in this mode return patches, not direct edits. Use non-secret labels and
the same profile identity across aliases of one agent. Set cost_per_token in integer
micro-units and max_spend in matching units; unspecified prices count as zero.
These are configured accounting limits, not provider billing guarantees.

The example shows default routing limits shared across one invocation, including parallel
lanes. Each attempt must fit in the remaining unit and shared budgets; allow room for
startup and checks in the shared deadline. Unknown token usage costs the entire reservation.
The per-unit max_attempts (default 2) includes rate limits. Only a usage limit triggers
explicit fallback: automatic routing excludes the limited name and cools its identity
for 60 seconds; pinned selection pauses. Normal retries also require new reservations.
When blocked, inspect `.agtoosa/runs.jsonl` for the selected routes, reasons and reserved
amounts, then correct the policy or wait before dispatching again. Resuming starts fresh
budgets. The builders result includes provider names and identities from this invocation
and completed units with Agtoosa-Builders trailers. Older merges lack that provenance.

Do not mix providers, privacy or routing with [legacy command adapters](agent-runs.md).
Legacy configurations keep direct worktree commands and their listed fallback order;
they do not gain hybrid privacy protections.
