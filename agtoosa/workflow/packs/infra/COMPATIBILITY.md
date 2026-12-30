---
name: infra-compatibility
description: What the infra pack works with
---

# Infrastructure pack: compatibility

## Supported

| Area | Value |
|---|---|
| Agtoosa | `>=0.0.7` |
| AI assistants | Any that can read files in the project. None loads the pack by itself: ask it to read `SKILL.md` |
| Tools | Any tool with a plan or dry-run step, such as Terraform, OpenTofu or Pulumi |
| Cloud | Any; the rules name no provider |

## Not covered

| Case | Status |
|---|---|
| Tools with no dry-run step | the first rule cannot be followed |
| Signature checks on packs | not implied by this pack; Agtoosa checks a SHA-256 |

The pack is Markdown and JSON only. It installs no code and needs no network.
