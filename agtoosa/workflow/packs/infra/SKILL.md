---
name: infra
description: Safe infrastructure changes and rollbacks
---

# infra

- Plan before apply; read the plan for deletions.
- Keep secrets out of code and state; use a secret store.
- Every change needs a rollback step written down first.
- Tag resources with an owner and a cost centre.
- Give each identity the least privilege its job needs.

## When to use it

Use this pack when the main risk is infrastructure or its security controls: deploy topology, least privilege, secrets handling or CI boundaries.

## Who enforces what

| Control | Enforced by |
|---|---|
| SHA-256 check, preview and `--yes` before a pack is installed | `agtoosa registry install` |
| Pack files stay inside `.agtoosa/packs/` | `agtoosa registry install` |
| Reading the infrastructure plan for deletions | You, or your CI |
| Approval of a production change | A person |

## Not for

- Weakening the checks that `agtoosa registry install` makes.
- Writing CI workflows or assistant hook settings: a pack never writes there.

## Suggested story shape

1. `/ag-plan`: write a STRIDE table and least-privilege criteria.
2. `/ag-build`: prove the plan output and the rollback in a non-production environment.
3. Architecture and security review: check every trust-boundary claim.
4. `/ag-ship`: a person approves the production apply.
