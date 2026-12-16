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
