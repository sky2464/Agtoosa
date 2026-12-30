---
name: infra
description: Safe infrastructure changes and rollbacks
---

# infra

- Plan before apply; read the plan for deletions.
- Keep secrets out of code and state; use a secret store.
- Every change needs a rollback step written down first.
- Tag resources with an owner and a cost centre.

## When to use it

Use this pack when the main work is infrastructure or its controls: deploy topology, least privilege, secrets handling and CI boundaries.

- Write infrastructure changes with a STRIDE table and least-privilege criteria.
- Record who reviews a production policy change before it is applied.
- Say which controls a tool enforces and which a person checks.

## What it does not cover

- Application security review: see `security`.
- Changing CI workflows or agent hooks: a pack only writes under `.agtoosa/packs/`.

## Suggested story shape

1. `/ag-plan`: write STRIDE and least-privilege criteria, and the rollback step.
2. `/ag-build`: save the plan output as evidence and have a person read it before anything is applied.
3. `/ag-ship`: release only when every criterion has a passing test or saved evidence.
