---
name: agtoosa-architecture
description: "Produce and check architecture documentation: C4 diagrams, wiki, audit, attestation."
---

<!-- agtoosa-managed-skill -->
# Architecture docs and audit

1. `agtoosa wiki build` generates the living C4 wiki. `agtoosa wiki metrics` shows coupling.
2. `agtoosa c4 export` prints C4 diagrams; `-o <file>` saves one.
3. `agtoosa audit -o <file>` reviews god nodes and dependency cycles. Without `-o` it overwrites `GRAPH_REPORT.md`.
4. `agtoosa graph drift visual` compares documented diagrams to the code.
5. `agtoosa attest generate` / `verify` records and checks a signed architecture attestation.
