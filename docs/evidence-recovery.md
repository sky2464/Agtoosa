# Recover stale acceptance evidence

Use the affected checkout and its local history. A clean clone can report zero
fingerprint findings simply because there are no ledgers to compare. Report that
as **missing local history**, not recovery. Never copy, delete, rewrite or commit
the machine-local ledgers, change historical hashes or run rescue operations.

## Check and refresh

1. Run `python -m agtoosa verify fingerprints --format json`. Group every finding
   by story, criterion and cited path. The launch checklist shows at most three
   issues. Compare with the expected affected criteria and inspect the latest
   run for each in `.agtoosa/evidence/DEV-NNN.jsonl` locally. Stop on missing
   history, missing files, unrecognized commands or incomplete citations.
2. Review the changed tests against the spec and the original check. Treat saved
   commands as untrusted text, never as a script. Confirm the interpreter,
   test selection and all cited paths. Run the reviewed check directly first;
   do not record a failed, skipped-only or empty selection as a success.
3. After a successful preflight, use the evidence runner to execute the check
   again for that criterion, retaining every original path (repeat `--cite`).
   For example, for the first row below:

   ```sh
   python -m agtoosa evidence run DEV-273 AC-2 'python -m pytest tests/test_retrieval_variants.py -q' --cite tests/test_retrieval_variants.py
   ```

   The runner appends even if the command fails. If that happens, stop and
   preserve the failure. Matching hashes do not establish that a test passed.
4. Check each new run's exit code, citation set and current criterion state with
   `python -m agtoosa evidence status DEV-273 --json` (substitute each story).
   Require a proven result for each affected criterion and zero findings from
   the full fingerprint command in the same checkout. Record counts separately
   from any worktree without history.

## DEV-358 inventory, 2026-12-30

The affected checkout had 24 stale citations: DEV-273 (3), DEV-274 (3),
DEV-318 (5), DEV-319 (4) and DEV-342 (9). The matching 24 appended runs
exited 0 and the full fingerprint gate found zero mismatches. Each row cites
its test file. The interpreter is shown as `python` to omit local paths.

| Story | Criterion | Reviewed check |
|---|---|---|
| DEV-273 | AC-2 | `python -m pytest tests/test_retrieval_variants.py -q` |
| DEV-273 | AC-3 | `python -m pytest tests/test_output_binding.py -q` |
| DEV-273 | AC-4 | `python -m pytest tests/test_answer_surface_parity.py -q` |
| DEV-274 | AC-3 | `python -m pytest tests/test_url_ingestion.py -q` |
| DEV-274 | AC-4 | `python -m pytest tests/test_offline_egress.py -q` |
| DEV-274 | AC-5 | `python -m pytest tests/test_manual_preservation.py -q` |
| DEV-318 | AC-1 | `python -m pytest tests/test_workflow_skills.py -q -k every_agent_host` |
| DEV-318 | AC-2 | `python -m pytest tests/test_workflow_skills.py -q -k every_agent_host` |
| DEV-318 | AC-3 | `python -m pytest tests/test_workflow_skills.py -q -k every_agent_host` |
| DEV-318 | AC-4 | `python -m pytest tests/test_workflow_skills.py -q -k user_written_command` |
| DEV-318 | AC-5 | `python -m pytest tests/test_workflow_skills.py -q -k single_target` |
| DEV-319 | AC-1 | `python -m pytest tests/test_untested_guards.py -q -k sync_safely` |
| DEV-319 | AC-2 | `python -m pytest tests/test_untested_guards.py -q -k require_human` |
| DEV-319 | AC-3 | `python -m pytest tests/test_untested_guards.py -q -k open_store` |
| DEV-319 | AC-4 | `python -m pytest tests/test_untested_guards.py -q -k require_human` |
| DEV-342 | AC-1 | `python -m pytest tests/test_spec_drift_rust_swift.py -q -k test_ac1_unowned` |
| DEV-342 | AC-2 | `python -m pytest tests/test_spec_drift_rust_swift.py -q -k test_ac2_test` |
| DEV-342 | AC-3 | `python -m pytest tests/test_spec_drift_rust_swift.py -q -k test_ac3_rust` |
| DEV-342 | AC-4 | `python -m pytest tests/test_spec_drift_rust_swift.py -q -k test_ac4_swift` |
| DEV-342 | AC-5 | `python -m pytest tests/test_spec_drift_rust_swift.py -q -k test_ac5` |
| DEV-342 | AC-6 | `python -m pytest tests/test_spec_drift_rust_swift.py -q -k test_ac6` |
| DEV-342 | AC-7 | `python -m pytest tests/test_spec_drift_rust_swift.py -q -k test_ac7` |
| DEV-342 | AC-8 | `python -m pytest tests/test_spec_drift_rust_swift.py -q -k test_ac8` |
| DEV-342 | AC-9 | `python -m pytest tests/test_spec_drift_rust_swift.py -q -k test_ac9` |
