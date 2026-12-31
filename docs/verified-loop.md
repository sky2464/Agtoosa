# Verified multi-story delivery

`agtoosa next auto` without a target retains its one-story, branch-only behavior.
The queue runner is opt-in. Use a clean Git branch dedicated to integration,
signed build-ready specs with acceptance criteria and owned files, and local
[routed provider configuration](routed-dispatch.md). Configure the operator
[policy and grants](autonomy.md) outside the checkout. No paid service is
enabled automatically.

For one criterion, the runner repeats the operator's test command against
the integrated story checkout. For several, add a top-level mapping such as
`"acceptance_commands":{"DEV-1":{"AC-1":"python -m pytest tests/test_a.py","AC-2":"python -m pytest tests/test_b.py"}}`
to the untracked dispatch configuration. Every criterion must have a real test.
The runner checks the branch evidence ledger again before archiving. These
local checks do not substitute for independent verification of the final SHA.

## Operating a queue

For example, after reviewing the project, driver and allowed providers:

```sh
agtoosa autonomy set full-auto --scope run --run rc1 --allow integrate
agtoosa next auto --run rc1 --until backlog-empty --limit 10 --delivery-driver /opt/team/delivery
agtoosa autonomy checkpoint --run rc1
agtoosa autonomy notifications --run rc1
```

This advances the current local branch by fast-forward only. It does not
publish. To stop at a release, use a new run, grant both permissions, and start
before building the final story of the next planned version:

```sh
agtoosa autonomy set full-auto --scope run --run rc2 --allow integrate --allow publish
agtoosa next auto --run rc2 --until release --delivery-driver /opt/team/delivery
```

The limit is 1 to 100 stories per invocation, default 10. Dispatch bounds
repair attempts inside each build. A refusal, unresolved dependency, failed
check, unsigned spec or incomplete run stops progress. A run at autonomous
level can prepare an isolated backlog candidate, but needs full-auto and the
appropriate grants to integrate. Lower modes cannot start a queue.
Release mode requires both grants before dispatch and only picks stories
in the earliest planned version. Already-finished releases need separate
reconciliation rather than building work from a later version.

## Trusted driver protocol

Supply an executable by absolute path outside the checkout. This is privileged
operator code, not a generated command or a model response. Never execute
untrusted checkout code with publishing credentials. The driver is bound to
its path and content for the run. It receives a single action argument,
JSON on stdin, and must emit one JSON object with no other output and exit
zero within 900 seconds. Credential-like environment variables are filtered.
Use an operator-managed credential helper if the integration requires one.

- `prepare`: in the isolated story checkout for the final version, update only
  existing package versions and the uv lockfile as needed. Do not commit.
  Return `{}`. Agtoosa checks version readiness and closes the local records.
- `verify`: collect authenticated test, independent review, architecture and CI
  results for the supplied full Git revision. Run from the candidate checkout
  before integration and again on the destination before publication.
  A pending result must not be treated as passing. The driver is responsible
  for submitting candidates to approved CI if needed and authenticating results.
- `publish`: only after both gates pass, publish the exact revision and version
  through the team's official release mechanism. Verify the remote result and
  return `{"published":true,"revision":"<full SHA>","version":"1.2.3"}`.

Input includes `story`, `criteria`, `builders`, `branch`, `base`, `revision`,
`until`, `stage`, and `version` (empty on ordinary stories). Example verification
shape, not evidence; replace every value with real results and include tests
for every criterion:

```json
{
  "tests": [{"story":"DEV-1","criterion":"AC-1","test":"tests/test_one.py::test_one","revision":"<full SHA>","passed":true}],
  "review": {"reviewer":"independent-maintainer","revision":"<full SHA>","passed":true},
  "architecture": {"revision":"<full SHA>","passed":true},
  "ci": {"revision":"<full SHA>","passed":true}
}
```

## Recovery

Use `agtoosa autonomy pause --run rc1` and `resume --run rc1` to control
progress at phase boundaries, not to kill an in-flight command. Repeat the
same invocation to recheck a candidate or continue after a limit. A stopped
run is terminal. Never replay a publication with an ambiguous outcome:
reconcile the remote tag, release and checksums first. Interrupted preparation
also requires manual inspection of the story worktree. If a process died
holding the delivery lock, first confirm no delivery process is active, then
remove the empty `agtoosa-delivery.lock` directory in the common Git directory.
Use a new run ID for a new target or a changed driver.
