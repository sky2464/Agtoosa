---
name: infra-examples
description: Worked example for the infra pack
---

# Infrastructure pack: examples

## Install it

```bash
agtoosa registry show infra            # what would be written
agtoosa registry install infra --yes   # writes .agtoosa/packs/infra/
```

Then point your assistant at the rules: "Read `.agtoosa/packs/infra/infra/SKILL.md` and follow it for this story."

## Example story: Move the uploads bucket to private access

Acceptance criteria that follow the rules:

- The plan shows no deleted or replaced resource.
- Anonymous reads of the bucket return 403.
- The application role can read and write only this bucket.
- The rollback step is written down and was run once in staging.

Tests to write first:

- Save the plan output and check it for `destroy` and `replace`.
- Request an object without credentials.
- Run the rollback in staging, then re-apply.

The example shows the shape of a good story. It is not proof that your change works; record your own test results.
