---
name: security
description: Security review checklist for changes
---

# security

- Treat every external input as untrusted and validate it.
- Check authentication and authorisation on every new route.
- Never log secrets or personal data.
- Pin dependencies and review advisories before upgrading.
- Say for each control whether it is enforced, evidenced or only guidance.

## When to use it

Use this pack when a change is security-sensitive: it crosses a trust boundary, handles credentials or personal data, or changes who can do what.

## Who enforces what

| Control | Class |
|---|---|
| SHA-256 check, preview and `--yes` before a pack is installed | Enforced by `agtoosa registry install` |
| Credential scan of a pack's files | Enforced by `agtoosa registry validate` and by install |
| STRIDE table and security criteria in a spec | Guidance, with evidence recorded in the spec |
| SAST, DAST and other scanners | Manual: record the command and its result when you run one |

## Not for

- Product scaffolds: use `web` or `api`.
- Infrastructure as the main subject: use `infra`.
- Claiming that a scanner ran without its recorded output.

## Suggested story shape

1. `/ag-plan`: write a STRIDE table and explicit security criteria.
2. `/ag-build`: test each refusal, and record evidence for every scanner you run.
3. Architecture and security review: look for overclaims as well as for holes.
4. `/ag-ship`: list what stayed manual or unverified.
