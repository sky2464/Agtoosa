# DEV-226: `agtoosa init` and `goal` — project intake, context files and readiness gates

> **Cycle:** DEV-226  
> **Wave:** 1 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#90](https://github.com/sky2464/Agtoosa/issues/90) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Every project needs the same three truths before agents work: what the product is, the stack, and how the team works. Conductor and the legacy generator both treat these as managed context files, and both separate new projects from existing ones.

**Source:** AgToosa-legacy [docs/AgToosa_Init.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Init.md), [template/Docs/AgToosa_Goal.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/template/Docs/AgToosa_Goal.md), [docs/AgToosa_Readiness.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Readiness.md); conductor's product / tech-stack / workflow context files and greenfield vs brownfield setup.

**Already in AgToosa (not to be duplicated):** `agtoosa setup` installs guardrails and `graph build` maps code. Nothing captures project goal, charter, epics or context files, and nothing audits readiness.

---

## 2. Scope

- `agtoosa init` interviews for charter, goal, epics; writes `docs/Master-Plan.md` charter plus `docs/context/product.md`, `tech-stack.md`, `workflow.md`. Brownfield mode pre-fills from the graph (languages, frameworks, entry points).
- `agtoosa goal project|story` clarifies outcome and success proof and writes a Goal Contract.
- `agtoosa status readiness` checks: context files have no placeholders, at least one real epic, spec directory exists, guard hooks installed, graph built and fresh.
- Re-running is safe and never overwrites edited files.

---

## 3. Acceptance Criteria

- **AC-1**: Greenfield and brownfield runs each produce populated context files.
- **AC-2**: Readiness lists each failed gate with the fix command.
- **AC-3**: Idempotent: second run changes nothing.
- **AC-4**: Placeholder detection covered by tests.

---

## 4. Dependencies

DEV-225. Context files are consumed by #38 lean context.

## 5. Delivered

Docs: docs/simple-flow.md. Tests: tests/test_intake.py.
