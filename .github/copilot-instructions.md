# GitHub Copilot Instructions

<!-- AGTOOSA_AGENT_RULES_START -->
## Architectural Guardrails & Graph-Native Workflow (AgToosa)

This repository is governed by AgToosa architectural knowledge graph and quality gates.
All AI agents working in this workspace must adhere to the following workflow:

1. **Pre-Flight Architecture Discovery**:
   Before modifying existing modules, classes, or dependencies, query the codebase topology and blast radius:
   ```bash
   agtoosa query "<feature_or_symbol>" --budget 1500
   ```

2. **Continuous Graph Synchronization**:
   Whenever you add, modify, or delete files, refresh the local knowledge graph:
   ```bash
   agtoosa graph build
   ```

3. **Architecture Quality Gate & Boundary Verification**:
   Before completing tasks or committing changes, verify architectural invariants (zero cycles, strict layer boundaries):
   ```bash
   agtoosa review
   ```
   Do not commit code if `agtoosa review` reports circular dependencies or unauthorized layer crossing.

4. **Emergency Rollback**:
   If an automated refactoring or migration causes architectural regressions, invoke:
   ```bash
   agtoosa refactor rollback
   ```
<!-- AGTOOSA_AGENT_RULES_END -->
