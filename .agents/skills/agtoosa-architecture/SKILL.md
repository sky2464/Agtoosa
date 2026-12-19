---
name: agtoosa-architecture
description: Produce and check architecture documentation: C4 diagrams, wiki, audit, attestation.
---

<!-- agtoosa-managed-skill -->
# Architecture docs and audit

1. `agtoosa wiki build` generates the living C4 wiki. `agtoosa wiki metrics` shows coupling.
2. `agtoosa c4` exports C4 diagrams.
3. `agtoosa audit` reviews god nodes and dependency cycles.
4. `agtoosa graph drift` compares documented architecture to the code.
5. `agtoosa attest generate` / `verify` records and checks a signed architecture attestation.
