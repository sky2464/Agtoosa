# Changelog

## Unreleased

Security and correctness fixes from a codebase review.

- Studio: refuses cross-origin requests and unknown `Host` headers, requires `Content-Type: application/json` for changes, and accepts changes only from this machine. A forwarded or tunnelled address under another host name is now refused.
- Refactor: patches and rollbacks can no longer reach outside the workspace or into `.git/` and `.agtoosa/`.
- Studio: fixed the script error that stopped the tabs from working, and escaped repository text in every view.
- Federation: `sync` no longer removes the workspace's own graph. Federated nodes are stored under `repo:<name>:` and stay out of symbol resolution and the workspace gate. Run `agtoosa graph build --clean`, then sync again, to repair a graph that was already affected.
- Git hooks: existing hooks are kept, and the gate hooks rebuild the graph before checking. Re-run `agtoosa guard --install-hooks` to update installed hooks.
- Architecture gate: checks imports between files (layer violations and import cycles), and blocks on a stale or missing graph, an unparsed file or a check that crashes. Projects that used to pass may now be blocked.

## 0.0.1 - 2026-12-19

First GitHub-hosted release: wheel and sdist, macOS/Linux/Windows standalone binaries, VS Code/Cursor VSIX, checksums and a Homebrew formula attached to the GitHub Release. PyPI publishing is optional and off by default.

- DEV-060: Zero-Friction Autopilot Governance (`docs/archive/specs/spec-DEV-060-zero-friction-autopilot-governance.md`)
- DEV-262: Master-Plan truth and legacy design reference (`docs/archive/specs/spec-DEV-262-master-plan-truth-and-legacy-design-reference.md`)
- DEV-263: Legacy ID migration ledger and missing story records (`docs/archive/specs/spec-DEV-263-legacy-id-migration-ledger-and-missing-story-records.md`)
- DEV-264: Pin and correct legacy design citations across ported specs (`docs/archive/specs/spec-DEV-264-pin-and-correct-legacy-design-citations-across-ported-specs.md`)
- DEV-267: Align spec authoring and parsing with SPEC-FORMAT and the Master-Plan queue (`docs/archive/specs/spec-DEV-267-align-spec-authoring-and-parsing-with-spec-format-and-the-ma.md`)
- DEV-265: Reconcile dropped legacy acceptance criteria in DEV-180 to DEV-196 (`docs/archive/specs/spec-DEV-265-reconcile-dropped-legacy-acceptance-criteria-in-dev-180-to-d.md`)
- DEV-266: Fix agtoosa migrate legacy for the real legacy project layout (`docs/archive/specs/spec-DEV-266-fix-agtoosa-migrate-legacy-for-the-real-legacy-project-layou.md`)
- DEV-268: Align agtoosa next with DEV-225 tributary and approval scope (`docs/archive/specs/spec-DEV-268-align-agtoosa-next-with-dev-225-tributary-and-approval-scope.md`)
- DEV-269: Connect documented installer scripts so health reports zero isolated nodes (`docs/archive/specs/spec-DEV-269-connect-documented-installer-scripts-so-health-reports-zero-.md`)
- DEV-270: Resolve scoped test calls and imports into verifies proofs (`docs/archive/specs/spec-DEV-270-resolve-scoped-test-calls-and-imports-into-verifies-proofs.md`)
