---
name: api-compatibility
description: What the api pack works with
---

# API pack: compatibility

## Supported

| Area | Value |
|---|---|
| Agtoosa | `>=0.0.7` |
| AI assistants | Any that can read files in the project. None loads the pack by itself: ask it to read `SKILL.md` |
| Service style | REST, gRPC and background workers |
| Language | Any; the rules name no framework |

## Not covered

| Case | Status |
|---|---|
| GraphQL schemas | not covered by the rules |
| Event-only systems with no request/response API | not covered by the rules |

The pack is Markdown and JSON only. It installs no code and needs no network.
