# Cited context packets (DEV-255)

`agtoosa context compile <target>` now ends every pack item with `[src: path:Lstart-Lend @revision | why: reason]`.
The revision is the first 12 characters of the file hash recorded at the last graph build. Items whose file changed
or disappeared since then carry `⚠️ stale` or `⚠️ missing` without needing a rebuild.

- `agtoosa context explain <target> [--hybrid] [--json]` lists what was included (with citation and reason), what was
  cut and why, which items are stale, and graph coverage: imports with no in-repo target (stdlib and third-party
  imports count here), unresolved calls, files in languages with no parser, and files over the 2 MB index limit.
- `agtoosa context eval [--rubric docs/context-rubric.json]` runs a small task rubric and compares pack tokens and
  recall with a plain-search baseline (read every indexed file that mentions any query term). Tokens are estimated
  at 4 characters per token on both sides. The pytest suite runs this path in CI.

## Budget and selection (DEV-286)

`context compile`, `context explain`, `agtoosa query` and the MCP context tools share one selection and one token
estimate (about 4 characters per token). `--budget` covers the whole pack; the default is 1,500.

- Criteria go in first, then open tasks, then finished tasks. At least a quarter of the free room is kept for code.
- Code is chosen by how many of the story's terms it covers per token, so a covered topic counts less the next time.
- Whatever does not fit is listed by `context explain` with the reason.
- "Coverage: ≥N% of best score" is a bound computed for that pack. It describes the score, not
  how useful the pack is for the task.

Usefulness is measured by `scripts/replay_context_selection.py`: it indexes the parent of past commits, uses the commit
subject as the query, and counts how many of the Python files changed by the commit are in the pack. Results on 40
held-out commits (107 changed files, `docs/evidence/dev-286-replay-result.json`):

| Budget | Before | After |
|---|---|---|
| 1,500 tokens | 2 (2%) | 47 (44%) |
| 6,000 tokens | 2 (2%) | 61 (57%) |

All commits come from this repository, and some subjects name the module they change, so expect other numbers elsewhere.
