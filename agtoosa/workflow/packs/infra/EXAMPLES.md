---
name: infra
description: Examples for the infra pack
---

# Examples: infra

## Install

```bash
agtoosa registry show infra
agtoosa registry install infra --yes
```

The first command lists the files. The second writes them under `.agtoosa/packs/infra/infra/`.

## Example story

```bash
agtoosa spec new "Move the job queue to a private subnet" --goal "Move the job queue to a private subnet" --change feature
```

Criteria that can be checked:

- The saved plan shows 0 resources destroyed.
- The worker role can read only the queue it consumes.
- The rollback command is in the spec and was run once in staging.
