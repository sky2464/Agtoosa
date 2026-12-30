---
name: web-compatibility
description: What the web pack works with
---

# Web pack: compatibility

## Supported

| Area | Value |
|---|---|
| Agtoosa | `>=0.0.7` |
| AI assistants | Any that can read files in the project. None loads the pack by itself: ask it to read `SKILL.md` |
| Frameworks | Any, including none |
| Rendering | Server-rendered, single-page and static |

## Not covered

| Case | Status |
|---|---|
| React-specific patterns | use `react` instead |
| Email templates and native apps | not covered by the rules |

The pack is Markdown and JSON only. It installs no code and needs no network.
