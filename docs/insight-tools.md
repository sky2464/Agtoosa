# Insight tools

All offline.

- **Logs and CI failures (DEV-254)**: `agtoosa logs ingest log|ci FILE` redacts secrets first, then mines templates (timestamps, ids, IPs, hex and numbers become placeholders), counts them with first and last line, collects failing test names and stack frames (Python, pytest, JavaScript, Go) and links each frame to a graph symbol when a graph exists. `agtoosa logs search WORDS` is BM25 keyword search over the templates. Semantic ranking is not part of the core because it would need embeddings. Re-ingesting the same content stores nothing new. Stored in `.agtoosa/evidence/logs.json`.
- **Stale evidence (DEV-218)**: `agtoosa freshness record KEY RESULT INPUT...`, `freshness stale` (exit 1 when something is stale), `freshness forget KEY`.
- **Decision-focused next step (DEV-219)**: `agtoosa decide [--story DEV-n] [--json]` gives one decision with at most two options and a recommendation.
- **Experience level (DEV-221)**: `agtoosa level show|set beginner|standard|expert|auto`. Counts of the commands you use stay in `.agtoosa/profile.json`; in `auto` they move the level, a fixed level never changes.
- **Overrides (DEV-223)**: `agtoosa override propose RULE SCOPE REASON`, then a person runs `override approve ID [--days N]` (max 90). `override list`, `override revoke ID`. Approved records live in `.agtoosa/overrides/approved.json` with an append-only `log.jsonl`; both are protected from agent edits.
- **Scaffolding (DEV-210)**: `agtoosa scaffold patterns|init PATTERN NAME|validate`. Patterns: layered (domain, app, infra), hexagonal (domain, ports, adapters), cli (core, commands). Validate checks Python imports point inward.
