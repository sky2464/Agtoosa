# Project knowledge graph (DEV-278)

One graph holds code, specs, tests, decisions, plan items, agent runs, pull requests and evidence, so one question gets one cited answer.

## Ask

```
agtoosa query project "which code, tests and decisions support DEV-278?" [--json]
```

The MCP tool `agtoosa_ask_project` returns the same JSON. Every answer line ends with a citation number. Each citation carries a freshness flag judged against the file on disk:

- `current`: the source file still hashes to the value recorded at the index run.
- `stale`: the file changed or is gone since the index run.
- `unknown`: no index run, or no recorded hash.

A question that matches nothing returns "No project records match this question." and no citations.

## What is ingested on `agtoosa graph build`

| Node | Edge | Source |
|---|---|---|
| `decision` | `decides` to stories, criteria and files it cites | `docs/adr/*.md`, `docs/decisions/*.md` (title `# ADR-n: Title`), `.agtoosa/decisions.jsonl` |
| `plan_item` | `plans` to its story and spec | table rows `\| # \| DEV-n \| Title \|` in `docs/Master-Plan.md` and `docs/plan/*.md` |
| `pr` | `reviews` to stories and files | `.agtoosa/prs.jsonl` |
| `agent_run` | `ran` to stories, files and tests | `.agtoosa/runs.jsonl` |
| (existing `file`) | `implements` to a story, `verifies` to a story or criterion | code files a spec names in its Tasks, Evidence, Files or Work packages, and test files that cite `DEV-n` with `AC-n` (DEV-310) |
| `evidence` | `proves` to what it is `evidenced_by` | mirrored from existing manual `evidenced_by` edges |

Spec links are read from the files again on every build, so removing a mention removes its link. Only exact file paths are linked, not folders. `agtoosa status plan`, `agtoosa next dry` and `agtoosa query project` show them.

Journals are JSON lines. PR: `number` (required), `title`, `state`, `url`, `merged_at`, `stories`, `files`. Run: `id` (required), `agent`, `status`, `started_at`, `summary`, `stories`, `files`, `tests`. Decision: `id` (required), `title`, `status`, `note`, `decides` (stories, criteria such as `DEV-1:AC-1`, or paths). Links are drawn only to nodes that exist.

## Survival

Decisions, plan items, runs, PRs and evidence survive `agtoosa graph build --clean` and the re-parse of the file they came from. A source that fails extraction (invalid JSON, missing required field) keeps its earlier records and is reported in the answer; a deleted source keeps its records, which read as `stale`. Manual `implements`, `verifies` and `evidenced_by` edges survive a re-parse of either endpoint.

## Studio

The **Story history** menu on Studio's Graph > Dependencies screen shows one story's chain with the same citations and freshness flags.
