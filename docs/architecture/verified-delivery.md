# Verified delivery in 0.1.0

The default installation uses the Python standard library. Indexing a workspace
does not start an AI provider. A graph report describes what the index knows;
it is not approval to merge or release code.

## Inspect the index

Run `agtoosa graph build`, then `agtoosa graph trust --json`. The same report
is available through the MCP resource `agtoosa://graph/trust`, the Studio
overview and the editor's graph trust command. Compare status, freshness,
file counts, edge provenance and unresolved references. Rebuild after changes;
Studio's embedded report describes the snapshot at render time. A complete
index is not a guarantee of semantic correctness.

## Execute a reviewed plan

1. Commit signed, build-ready specs. Give each package exact owned paths,
   explicit dependencies and a verification command. The queue will not
   dispatch a story with missing prerequisites.
2. Configure [providers and privacy](../hybrid-agents.md) and [routing limits](../routed-dispatch.md)
   in local, untracked settings. The router filters ineligible candidates before
   scoring. An override is a restriction, not approval to bypass policy.
3. Start with one story using `agtoosa next auto --story DEV-1`. Dispatch
   creates isolated Git worktrees and checks the lane and its integration.
   A model's summary does not prove any acceptance criterion.
4. For unattended work, configure [controls](../autonomy.md) and the trusted
   [delivery driver](../verified-loop.md). The runner checks the local
   evidence ledger, archives the candidate on its story branch and asks the
   driver for evidence at that exact revision. Every criterion needs a passing
   test. Review must be independent of all builders, and architecture and CI
   must also pass. A local fast-forward cannot substitute for a remote release.
5. For a release, the driver prepares manifest changes before verification
   and confirms publication after destination verification. Grant integration
   and publication separately. A stopped or ambiguous publication must be
   reconciled with the remote release, not blindly retried.

## Qualification and limits

Run `python -m pytest tests/test_release_qualification.py tests/test_verified_loop.py -q`.
The fixture uses real Git worktrees and an isolated operator home. It rejects
stale CI, resumes the original revision and checks client and package contracts.
Model responses and external attestations are simulated. These tests establish
neither live provider availability nor the trustworthiness of a team's driver.
Run agents only in an environment appropriate for executing the project's tests.

The [scale guide](../scale-gate.md) records 25, 500 and 5,000 module runs,
including index and refresh durations, query latency and Python allocation
peaks. Compare matched profiles on the same machine before setting a performance
budget. Synthetic measurements are not a service-level guarantee.
