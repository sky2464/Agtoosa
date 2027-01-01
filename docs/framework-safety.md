# Right-sized tests, maintenance mode and undo

## `agtoosa test scope [files] [--base-ref REF] [--run] [--ask] [--skip]`
Decides whether tests are needed from the changed files (git, or the files you list). Docs and config changes: not needed. Source
changes: required, with the tests named for the module (`tests/test_<module>.py`), or if none, tests that import it. `--ask` always
requires; `--skip` is explicit. If the change set cannot be determined the verdict is `unknown`, never "not needed".

`--base-ref origin/main` counts every file the branch changed, committed or not. `--run` starts the chosen tests and returns their
result; after a pass it does not repeat them until code, tests or configuration change. The pass is stored in
`.agtoosa/test-scope.json` and only saves time on this machine: related tests are a quick check, and CI runs them all after the merge.

With a project graph (`agtoosa graph build`), the selection is single tests: those the graph links to the changed functions through
their callers, tests that run the changed command, tests that use a changed constant or read a changed file, and tests that scan
the repository itself. Comments, and files no test reads, need none. `--json` gives the reason for each test. Without a graph, or for
code in a language the tests do not reach, whole test files are chosen by name as above.

## `agtoosa maintenance on|off|status`
Framework files (workflow skills, adapter rule files, `.claude/settings*.json`, `.agtoosa/hooks`, `structure.yml`, `skills.yml`,
`evidence.yml`, `docs/constitution.md`) are denied to agent writes by the hook guard (`framework_file_protected`). A person runs
`agtoosa maintenance on <reason> [--minutes N]` (default 60, max 480) to open a window; it closes itself. Agents cannot open it or edit
its state file. Enforcement is the hook guard, so it covers agent tool calls, not edits you make yourself.

## `agtoosa undo [list|last|id <ID>] [--force]`
`agent-init`, adapter and skill installs and `spec new|approve|amend` write through `core/safe_write`: content that looks like a
credential is refused (mark a known test value `# agtoosa: allow-secret`), and the previous file is journaled in `.agtoosa/undo`
(newest 50). Undo restores the file, or removes it if the command created it, and refuses if the file was edited since. Only commands
that use safe write are covered; it is not a full-tree backup.
