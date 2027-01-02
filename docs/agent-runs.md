# Agent runs from specs (DEV-281)

```
agtoosa build DEV-n --dispatch [--agent NAME] [--parallel N] [--test "CMD"] [--json]
```

A story with several packages falls back to the ordinary one-task loop, with exit code 0, when worktrees are unavailable, the main tree has uncommitted changes or no agent is configured: it prints `Parallel lanes ran sequentially: <reason>.` and the next command. `--parallel 1` skips that check. For agents you start yourself, use `agtoosa lane` ([delivery.md](delivery.md)).

The story must be build-ready with a committed spec. It needs a signed approval only when the policy sets `approvals.require_signature` (see [policy.md](policy.md)).

## Configure an adapter

`.agtoosa/dispatch.json` (local, never committed; a tracked copy is refused):

```json
{
  "default": "my-agent",
  "adapters": {
    "my-agent": {"argv": ["my-agent", "--non-interactive"]},
    "other-agent": {"argv": ["other-agent", "--non-interactive"]}
  },
  "fallback": ["other-agent"],
  "test_command": "python -m pytest -q",
  "token_budget": 200000,
  "time_budget_seconds": 1800,
  "max_attempts": 2,
  "parallel": 2,
  "check_timeout_seconds": 900
}
```

The command runs in the run's worktree with the prompt on stdin: the unit to do, the spec's acceptance criteria, the cited context pack (DEV-282) and, on a retry, why the last attempt failed. It may write `{"tokens_used": n, "summary": "..."}` to `$AGTOOSA_RESULT_FILE`.

The time budget covers all attempts of one unit and is enforced by killing the process group. The token budget relies on what the command reports; without a report it is estimated at 4 characters per token from the prompt and output, which undercounts real model use.

## Units and order

A unit is a work package, or each open task in turn when the spec has none. A package ticks the tasks it lists:

```
## Work packages

- **WP-1**: parser | files: src/parser/ | tasks: 1.1
- **WP-2**: cli | files: src/cli.py | tasks: 1.2 | depends: WP-1
```

The [table form](delivery.md) works too. A task is ticked once every package that lists it is in. A package with no `tasks:` ticks nothing. A package may change only its `files` and `tests/`.

## What happens to a result

1. The run works on `agtoosa/run/<story>-<unit>` in `.agtoosa/lanes/`.
2. Its changes must pass the guards below, the test command, then `graph build` and `review --strict`. A failure retries with the output fed back.
3. It is merged into `agtoosa/story/DEV-n`, checked again there, ticked, given an evidence line and committed.
4. You open the one pull request for the story from that branch. Nothing is pushed or merged into your branch.

A unit that fails, exceeds a budget, breaks a rule or hits a usage limit stops and leaves a decision card (`agtoosa plan report --digest`). Its dependents are not dispatched; independent units carry on, except after a rule violation or usage limit. Dispatching again skips what already landed. To start the story over, delete the story branch and `.agtoosa/lanes/`.

Each run is recorded in `.agtoosa/runs.jsonl` (an `agent_run` node linked to its task at the next `graph build`), with its diff and log in `.agtoosa/runs/`. Each finished task also appends a local measurement record to `.agtoosa/metrics/runs.jsonl` (duration, model tokens, changed files and pack hit share; an unreadable value is unknown, never zero); `agtoosa status` shows them with the number of tasks behind each and proposes a slice budget change after at least 10 tasks, applied only with `agtoosa status --accept-budget`. `agtoosa live-status` lists runs in progress.

`agtoosa next auto` runs a build-ready story through the dispatcher, checks readiness and writes draft PR text under `.agtoosa/runs/<story>-pr.md`; it stops at `agtoosa/story/DEV-n` and never pushes, merges into your branch, releases or deploys. `agtoosa onboard` offers a safe dispatch preset for detected AI CLI tools; `doctor` reports it.

A real run with OpenCode on a small fixture story passed (675 tokens, 3.3 s, pack hit share 1.0); see [evidence/dev-289-real-agent-run.md](evidence/dev-289-real-agent-run.md) and the JSON beside it. Claude Code, Codex and Gemini CLI were installed here but could not authenticate in this environment, so the recorded run used OpenCode.

## Studio runs view (DEV-297)

`agtoosa graph view --serve` has an **Agents** section. It lists the units that have run, for each story, with state, agent, attempts, time, tokens and fallback switches, and refreshes every few seconds. Opening a run shows its test and gate results, changed files, diff, log and handoff note; diffs and logs over 200,000 bytes are cut. Waiting decision cards and spec approval state come with the command to run in a terminal. The list cannot approve, merge or start a run; **Ready to run** above it can start one when a person opened Studio from its one-time link (DEV-291).

It needs the link Studio printed when it started, and a read-only scan Studio does not have it. Tokens for a unit in progress are counted after each attempt, and its diff and log appear when the run ends.

## Handoff notes

Every run that does not pass writes `.agtoosa/runs/<run-id>.handoff.md`: the unit, why it stopped, the next action, the acceptance criteria, what is unproven, changed files, check output, and where the diff and log are. It is built from what the dispatcher recorded, secrets are redacted, and it is limited to 8000 characters. The next dispatch of that unit puts the latest note in the prompt, fenced as untrusted data. A unit starts again from the story branch, so the earlier changes are only in the saved diff.

## Backup agents

`fallback` lists other adapters from `adapters`, in order. Without it, a usage limit stops the dispatch.

- Only a usage limit moves to the next adapter: a non-zero exit whose output reports one. Failed checks, guard violations, budget overruns, timeouts and other errors never do.
- The next adapter continues in the same worktree with the handoff note, under what is left of the unit's time and token budgets, and passes the same guards, tests and gate. A limited run does not use up one of `max_attempts`.
- When every listed adapter is limited, the run stops as `paused` and the decision card says so.
- Each switch is recorded in the run's `switches` in `.agtoosa/runs.jsonl`, with `from`, `to`, `reason` and `at`. The record's `agent` is the one that did the latest work.
- Each unit starts with the first adapter. `--agent NAME` picks that first one; the rest of `fallback` follows it.

## A dispatch that died

```
agtoosa build DEV-n --dispatch --recover
```

The lock (`.agtoosa/dispatch.lock/owner.json`) names its process, start identity, host and a heartbeat. The next dispatch reclaims it when that process is gone, and refuses, changing nothing, when the owner is alive, on another host or unreadable. Every dispatch then recovers first; `--recover` does only that and reports each item.

- Recorded agent, test and gate process groups are stopped. If one cannot be confirmed stopped, nothing else happens.
- Each unfinished run is closed as `interrupted`: its diff (secrets redacted, secret-named files left out) and a note go to `.agtoosa/runs/`, and a decision card is left. The unit runs again from the story branch; it does not resume.
- A half-finished integration in the story worktree is saved as `<run-id>.integration.patch` and reset. A change the dead run did not record as its own is never discarded: dispatch stops and names the files.
- If git config or hooks changed since the run died, recovery stops before running git there.

A process that starts its own session leaves its process group and is not stopped. Liveness checks need macOS or Linux; on Windows a leftover lock is refused.

## Guards, and their limit

A result is refused, without retry, if the run changed: framework or agent instruction files, specs, the plan, `.agtoosa/`, secret-named files, symbolic links, files outside its package, other branches or tags, your checkout, or git config and hooks. Agent processes get `GIT_ALLOW_PROTOCOL=none`; test processes also lose credential-named environment variables.

These guards detect and refuse. **They are not a sandbox.** The agent command and the tests of the code it wrote run with your user's permissions and can reach the network and any file you can. Run adapters inside a container or VM when you do not trust them. A run can also weaken its own proof, for example by editing tests, so review the story branch before merging it.
