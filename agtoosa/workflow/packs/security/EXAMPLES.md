---
name: security-examples
description: Worked example for the security pack
---

# Security pack: examples

## Install it

```bash
agtoosa registry show security            # what would be written
agtoosa registry install security --yes   # writes .agtoosa/packs/security/
```

Then point your assistant at the rules: "Read `.agtoosa/packs/security/security/SKILL.md` and follow it for this story."

## Example story: Add password reset by email

Acceptance criteria that follow the rules:

- The response is the same for known and unknown addresses.
- A token works once and expires after 30 minutes.
- Tokens never appear in logs.
- More than five requests an hour for one address are refused.

Tests to write first:

- Compare the two responses, including their timing.
- Reuse a token, then use an expired one.
- Search the captured log output for the token.
- Send six requests in a row.

The example shows the shape of a good story. It is not proof that your change works; record your own test results.
