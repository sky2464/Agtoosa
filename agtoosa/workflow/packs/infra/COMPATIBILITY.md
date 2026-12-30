---
name: infra
description: What the infra pack works with
---

# Compatibility: infra

| What | Value |
|---|---|
| Agtoosa | the version that ships this pack |
| Scope | Any infrastructure-as-code tool; the rules name none |
| Format | Markdown and JSON; no code is installed |
| Network | not needed to install |

Any agent that can read Markdown files can follow the pack. It has not been tested against each agent.

## Limits

- The pack never runs plan or apply.
- A person must review production policy changes.
