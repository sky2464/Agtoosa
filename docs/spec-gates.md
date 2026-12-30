# Constitution and spec quality gates

## Constitution (`docs/constitution.md`)
`agtoosa constitution init|check|amend`. Each principle is `- **P-n** [error|warn]: text`, optionally followed by one indented
`check:` line: `require-section <heading>`, `require <regex>`, `forbid <regex>` or `max-tasks <n>`. `forbid` also applies to the
Master-Plan. Error-level violations block `spec approve`; principles with no check are reported as advisory (not machine-checkable).
`constitution amend "why"` bumps the version and logs the change. A `## Versioning` section holds the release numbering rule; see
[release planning](release-planning.md).

## Spec quality (`agtoosa spec clarify|checklist|analyze DEV-n`)
* `clarify`: open `[NEEDS CLARIFICATION: ...]` markers (must-fix), vague words and unobservable criteria (should-fix) with the question to ask.
* `checklist`: pass/fail requirements checklist.
* `analyze`: duplicate criteria, tasks citing missing criteria, a Done spec with open tasks, ids in no spec or plan, plan row mismatch.

Must-fix items exit 1 and block `spec approve`. These are text checks; they cannot judge whether a criterion is *right*, only whether it is
checkable, consistent and complete on the page.

## Skill routing (`agtoosa skill route|check`)
`skill route "<request>"` picks a workflow skill deterministically: highest priority, then most distinct trigger phrases matched,
then longest trigger, then name. It prints every candidate. No match uses the fallback (default `ag`, or
`default_fallback` in `.agtoosa/skills.yml`) and says so. Deprecated skills redirect to `replaced_by`. Triggers match whole words only.
When the answer is an opt-in command that is not installed, it prints the command that installs it.
`skill check` validates the catalog. Project routes live in `.agtoosa/skills.yml`:

```yaml
default_fallback: ag
skills:
  my-skill:
    priority: 30
    triggers: [release notes, changelog]
    description: Draft release notes
```
Routing is keyword-based; it does not understand intent beyond the trigger phrases you configure.
