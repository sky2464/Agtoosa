# Operations: cost, queue, live status, maintainer, agent memory

Everything here is **local-only and offline**. Nothing calls a model. The one optional network use is the live-status webhook, which is off unless you configure it and must pass the policy network check.

| Command | Purpose | Network |
|---|---|---|
| `agtoosa economics report [transcript.jsonl] [--top N] [--json]` | Cache read ratio, relative cost by token kind, most costly turns, chatter turns (DEV-248) | none |
| `agtoosa economics resume-check [transcript.jsonl]` | Warns only when the context is large **and** the session has been idle past the cache window | none |
| `agtoosa queue add\|status\|run\|concurrency` | File-backed run queue in `.agtoosa/queue/queue.json` (DEV-249) | none |
| `agtoosa live-status record\|show\|--line` | Coarse status such as "running tests" from a fixed vocabulary (DEV-250) | none (webhook optional) |
| `agtoosa maintainer validate\|plan` | Plan a multi-repo maintainer run from `docs/maintainer/manifest.yml` (DEV-251) | none (facts are passed in) |
| `agtoosa agent-memory lint\|curate\|apply\|write\|show ROLE` | Soul, persona and memory layers (DEV-252) | none |

Costs are relative weights (input = 1, cache write = 1.25, cache read = 0.1, output = 5), not prices.

## Queue
A usage-limit error puts the item back to waiting **without spending an attempt** and pauses the whole queue until the reset time in the message (or 30 minutes). Other failures retry up to 3 times. Items left running by a dead process are recovered on the next `queue run` or `queue status`.

## Live status
Hook the `record` command to tool events (`agtoosa live-status record` reads the hook JSON on stdin). Only the tool name is read (and for Bash, whether it looks like a test run); file names, commands and content are never stored. Optional webhook: put an `https://` URL in `.agtoosa/live-status.webhook`. A broken sink never breaks the run. `agtoosa live-status --line` prints one line under 120 characters for a shell prompt, and an empty line when no agent runs. `agtoosa next --hint` prints the next command and why, and runs nothing.

## Maintainer routine
`docs/maintainer/manifest.yml` lists repos with `profile` (library, app, docs, infra), `visibility`, `max_open_prs` (circuit breaker: at or above it, no writes), `max_issues_per_run` and `report` (counts or full; public repos always counts). State in `docs/maintainer/state.json` remembers the last reviewed sha and filed fingerprints so reruns resume and never duplicate. Exactly one repo per run carries fix work, rotating. CI validates the manifest when present.

## Agent memory
Files live in `.agtoosa/agents/<role>/`. `soul.md` and `persona.md` can only be changed by a person at an interactive terminal (agents are blocked, and the hook guard denies edits to them). `memory.md` is writable by agents. `lint` finds duplicates, conflicts (opposite polarity on the same subject), stale dated entries (`[YYYY-MM-DD]` older than 180 days) and size overruns. `curate` only writes `memory.proposed.md` and a diff; `apply` is human-only and conflicts are never auto-resolved. `write --append` dates each new memory entry that has no date (text without bullets becomes dated bullets), so stale entries can be found.
