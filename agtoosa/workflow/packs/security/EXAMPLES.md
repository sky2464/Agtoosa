---
name: security
description: Examples for the security pack
---

# Examples: security

## Install

```bash
agtoosa registry show security
agtoosa registry install security --yes
```

The first command lists the files. The second writes them under `.agtoosa/packs/security/security/`.

## Example story

```bash
agtoosa spec new "Let users upload a profile picture" --goal "Let users upload a profile picture" --change feature
```

Criteria that can be checked:

- A file whose content is not PNG or JPEG is refused with 415.
- A name such as `../../etc/passwd` is stored under a generated name.
- A user cannot replace another user's picture (403).
