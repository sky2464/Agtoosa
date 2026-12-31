# Operations: cost, queue, live status, maintainer, agent memory

Nothing here calls a model. Everything is **local and offline** except three `agtoosa maintainer` commands that use GitHub through your own `gh` sign-in, and the live-status webhook, which is off unless you configure it and must pass the policy network check.

| Command | Purpose | Network |
|---|---|---|
| `agtoosa economics report [transcript.jsonl] [--top N] [--json]` | Cache read ratio, relative cost by token kind, most costly turns, chatter turns (DEV-248) | none |
| `agtoosa economics resume-check [transcript.jsonl]` | Warns only when the context is large **and** the session has been idle past the cache window | none |
| `agtoosa queue add\|status\|run\|concurrency` | File-backed run queue in `.agtoosa/queue/queue.json` (DEV-249) | none |
| `agtoosa live-status record\|show\|--line` | Coarse status such as "running tests" from a fixed vocabulary (DEV-250) | none (webhook optional) |
| `agtoosa maintainer validate\|plan` | Plan a multi-repo maintainer run from `docs/maintainer/manifest.yml` (DEV-251) | none (facts are passed in) |
| `agtoosa maintainer labels [--apply]` | Compare the repository's labels with `docs/github-labels.json` (DEV-338) | GitHub, through `gh` |
| `agtoosa maintainer surface-audit` | Compare the repository's settings with `docs/github-surface-manifest.json` | GitHub, through `gh`; read-only |
| `agtoosa maintainer branches [--days N] [--apply]` | List merged branches, and delete them with `--apply` | GitHub, through `gh` |
| `agtoosa maintainer readiness` | The launch checklist, same as `agtoosa ship all --readiness` | none |
| `agtoosa agent-memory lint\|curate\|apply\|write\|show ROLE` | Soul, persona and memory layers (DEV-252) | none |

Costs are relative weights (input = 1, cache write = 1.25, cache read = 0.1, output = 5), not prices.

## Queue
A usage-limit error puts the item back to waiting **without spending an attempt** and pauses the whole queue until the reset time in the message (or 30 minutes). Other failures retry up to 3 times. Items left running by a dead process are recovered on the next `queue run` or `queue status`.

A drain runs commands concurrently up to the shared cap (`agtoosa queue concurrency --n 2`; default 1). When paused, it finishes in-flight commands without claiming more. Run it again after the reset.

`agtoosa queue run --json` reports distinct items attempted by this drain (`ran`), total invocations (`attempts`), and their last outcomes (`done`, `failed`, `waiting`). The queue-wide `paused` and `paused_until` fields distinguish a limit from failure. Exit 1 means at least one item exhausted its retries in this drain. Success, no work and a pause alone exit 0; older failures do not affect the result.

Use `agtoosa -C "project folder" queue run` to run commands with that existing directory as their working directory. Without `-C`, commands run in the caller's directory. Relative paths resolve there without changing the parent's directory. A missing workspace is an error.

The executor enforces each command's `--max-seconds`. Elapsed time alone never requeues a live worker's job. Recovery checks the worker PID and, when available, its process start time to detect PID reuse. A replacement claim rejects late results from the previous worker.

## Live status
Hook the `record` command to tool events (`agtoosa live-status record` reads the hook JSON on stdin). Only the tool name is read (and for Bash, whether it looks like a test run); file names, commands and content are never stored. Optional webhook: put an `https://` URL in `.agtoosa/live-status.webhook`. A broken sink never breaks the run. `agtoosa live-status --line` prints one line under 120 characters for a shell prompt, and an empty line when no agent runs. `agtoosa next --hint` prints the next command and why, and runs nothing.

## Maintainer routine
`docs/maintainer/manifest.yml` lists repos with `profile` (library, app, docs, infra), `visibility`, `max_open_prs` (circuit breaker: at or above it, no writes), `max_issues_per_run` and `report` (counts or full; public repos always counts). State in `docs/maintainer/state.json` remembers the last reviewed sha and filed fingerprints so reruns resume and never duplicate. Exactly one repo per run carries fix work, rotating. CI validates the manifest when present.

## Repository upkeep
`labels` and `branches` change nothing without `--apply`. `--repo owner/name` picks another repository, `--json` prints the full result. Exit codes: 0 fine, 1 the settings differ (`surface-audit`) or a must-have is missing (`readiness`), 3 the command could not finish.

- **Labels.** `docs/github-labels.json` is `{"version": 1, "labels": [{"name", "color", "description"}]}`. Missing labels are created and different ones updated. Labels that only GitHub has are left alone; none is ever deleted.
- **Settings.** `docs/github-surface-manifest.json` is `{"version": 1, "settings": {...}, "topics": [...]}`. Settings can name `description`, `homepage`, `default_branch`, `visibility`, `has_issues`, `has_wiki`, `has_projects` and `has_discussions`. Listed topics must be present; extra ones are fine.
- **Branches.** A branch counts as merged when its pull request was merged into the default branch and it has no commit since. A branch merged without a pull request is not listed. The default branch, protected branches, branches an open pull request uses and names that start with a dash or hold unusual characters are never deleted. Each branch is read again just before it is deleted. Local branches are not touched.

## Agent memory
Files live in `.agtoosa/agents/<role>/`. `soul.md` and `persona.md` can only be changed by a person at an interactive terminal (agents are blocked, and the hook guard denies edits to them). `memory.md` is writable by agents. `lint` finds duplicates, conflicts (opposite polarity on the same subject), stale dated entries (`[YYYY-MM-DD]` older than 180 days) and size overruns. `curate` only writes `memory.proposed.md` and a diff; `apply` is human-only and conflicts are never auto-resolved. `write --append` dates each new memory entry that has no date (text without bullets becomes dated bullets), so stale entries can be found.
