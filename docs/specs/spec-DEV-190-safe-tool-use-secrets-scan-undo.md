# DEV-190: Safe Tool Use, Secrets Scan & Undo for File-Writing Commands

> **Cycle:** DEV-190  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#47](https://github.com/sky2464/Agtoosa/issues/47)

## 1. Goal Contract

- Outcome: file-writing AgToosa commands refuse credentials in what they write and can be undone.
- Success proof: `agtoosa undo` restores the file a command last wrote, or removes it if the command created it.

## 2. Acceptance Criteria

- **AC-1**: Content that looks like a credential is refused before anything is written, unless marked `agtoosa: allow-secret`.
- **AC-2**: Each write is journaled in `.agtoosa/undo` (newest 50) and undo restores or removes the file.
- **AC-3**: Undo refuses if the file was edited since or written again by a later command, unless `--force`.

## 3. Tasks

- [x] **Task 1.1**: Safe write and undo journal (`agtoosa/core/safe_write.py`)
- [x] **Task 1.2**: Wire into agent-init, adapters, skill install and spec commands; `agtoosa undo`

> **Note:** Legacy source spec: [docs/archived/spec-DEV-190.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-190.md).

---

## 5. Delivered

Docs: docs/framework-safety.md. Tests: tests/test_framework_safety.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Should) |
