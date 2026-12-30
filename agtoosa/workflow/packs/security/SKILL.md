---
name: security
description: Security review checklist for changes
---

# security

- Treat every external input as untrusted and validate it.
- Check authentication and authorisation on every new route.
- Never log secrets or personal data.
- Pin dependencies and review advisories before upgrading.

## When to use it

Use this pack when a change is security-sensitive: threat modelling, evidence and trust-boundary review.

- Write a STRIDE table and security criteria for the feature.
- Say for each control whether it is guided, evidenced or enforced.
- Record the command and output of every scanner you rely on.

## What it does not cover

- Product guidance for a UI or an API: see `web` or `api`.
- Infrastructure topology: see `infra`.
- Replacing a human review of trust-boundary changes.

## Suggested story shape

1. `/ag-plan`: write the STRIDE table and a criterion for each threat you will mitigate.
2. `/ag-build`: prove each mitigation with a failing-case test, and claim only what the evidence shows.
3. `/ag-ship`: release only when every criterion has a passing test or saved evidence.
