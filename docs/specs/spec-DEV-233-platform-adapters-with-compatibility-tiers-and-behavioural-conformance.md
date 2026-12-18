# DEV-233: Platform adapters with compatibility tiers and behavioural conformance scenarios

> **Cycle:** DEV-233  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#97](https://github.com/sky2464/Agtoosa/issues/97) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Claiming support for a tool is cheap; proving it is not. The legacy repo defined three compatibility tiers (`Install-tested`, `Render-tested`, `Scenario-tested`) and fixed proof tasks per platform.

**Source:** AgToosa-legacy adapters for Cursor, Claude Code, Codex / OpenCode, GitHub Copilot, VS Code, Windsurf and Gemini; [docs/AgToosa_Compatibility_Contract.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Compatibility_Contract.md); [docs/AgToosa_Behavioral_Conformance.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Behavioral_Conformance.md).

**Already in AgToosa (not to be duplicated):** `agtoosa skill install` covers Claude, Antigravity and Cursor; `agent-init` writes AGENTS.md, CLAUDE.md and rules for Cursor, Windsurf, Copilot.

---

## 2. Scope

- Adapter generator for every platform in the legacy list, driven by one source of truth.
- Per-platform tier recorded in a machine-readable matrix; README only claims what the tier proves.
- Scenario corpus: fixed tasks with expected workflow artifacts, runnable per platform, results stored as evidence.

---

## 3. Acceptance Criteria

- **AC-1**: Matrix file lists tier and last evidence per platform.
- **AC-2**: Render tests run in CI for every adapter.
- **AC-3**: A failing scenario downgrades the claim automatically.

---

## 4. Dependencies

#49 same behaviour across tools, #80 detect installed CLIs, #55.

---

## 5. Delivered

Docs: docs/adapters.md. Tests: tests/test_platform_tools.py.
