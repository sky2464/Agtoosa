---
name: ext-ml-pipeline-compatibility
description: What the ext-ml-pipeline pack works with
---

# ML pipeline pack: compatibility

## Supported

| Area | Value |
|---|---|
| Agtoosa | `>=0.0.7` |
| AI assistants | Any that can read files in the project. None loads the pack by itself: ask it to read `SKILL.md` |
| Work | Tabular, text and vision pipelines, trained in batches |
| Tools | Any training framework or experiment tracker |

## Not covered

| Case | Status |
|---|---|
| Online and reinforcement learning | not covered by the rules |
| Prompt-only applications with no training step | only the evaluation rules apply |

The pack is Markdown and JSON only. It installs no code and needs no network.
