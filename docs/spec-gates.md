# Constitution and spec quality gates

## Constitution (`docs/constitution.md`)
`agtoosa constitution init|check|amend`. Each principle is `- **P-n** [error|warn]: text`, optionally followed by one indented
`check:` line: `require-section <heading>`, `require <regex>`, `forbid <regex>` or `max-tasks <n>`. `forbid` also applies to the
Master-Plan. Error-level violations block `spec approve`; principles with no check are reported as advisory (not machine-checkable).
`constitution amend "why"` bumps the version and logs the change.

## Spec quality (`agtoosa spec clarify|checklist|analyze DEV-n`)
* `clarify`: open `[NEEDS CLARIFICATION: ...]` markers (must-fix), vague words and unobservable criteria (should-fix) with the question to ask.
* `checklist`: pass/fail requirements checklist.
* `analyze`: duplicate criteria, tasks citing missing criteria, a Done spec with open tasks, ids in no spec or plan, plan row mismatch.

Must-fix items exit 1 and block `spec approve`. These are text checks; they cannot judge whether a criterion is *right*, only whether it is
checkable, consistent and complete on the page.
