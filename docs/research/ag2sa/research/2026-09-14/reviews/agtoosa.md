# AgToosa repository review — 2026-09-14

## Verdict

AgToosa is a useful source of product requirements for a successor: repository-owned planning, portable assistant adapters, explicit evidence boundaries, protected project documents, and recoverable installation. It is also substantial executable software, not simply a prompt collection. However, its expanded feature surface has outgrown its template-generator architecture. A clean successor should retain the workflow concepts and build one packaged, testable core with thin assistant adapters. Do not carry forward the existing distribution and documentary state machinery wholesale.

This review concerns `sky2464/AgToosa` at **`04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197`**, dated 2026-09-09, reporting **v0.3.63**. The checked-in [LICENSE](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/LICENSE#L1-L21) identifies **MIT**, copyright 2026 AgToosa. This is license identification, not a legal assessment.

## Scope and measured evidence

Inspected the README, maintainer guidance, architecture, install/update/apply and transaction code, proof and scenario providers, project templates, contracts, npm wrapper, CI configuration, and selected tests. Repository instructions were treated as review context; no lifecycle implementation or external publication was initiated.

Measured from `git ls-files`: **1,456 tracked files**, including **1,076 `.md` files**, **277 template files totaling 882,817 bytes**, and **1,302 Bats declarations**: 1,290 in `tests/agtoosa.bats` plus 12 Product Truth tests. These counts include fixtures and archived documents; they are not production module or coverage counts. [Inventory](../evidence/agtoosa-inventory.json).

Observed verification:

| Check | Result and boundary |
|---|---|
| `bash scripts/test-fast.sh` | Passed: version/template guards, Product Truth checks, 12 Product Truth tests, 40 selected generator tests. Full suite not run. [Log](../evidence/agtoosa-test-fast.log) |
| Product Truth with `--as-of 2026-09-14` | Passed; reconciles 20 commands × 6 targets, 120 cells. Explicitly static conformance/freshness. [Log](../evidence/agtoosa-product-truth-current.log) |
| Clean temporary Codex install and same-version update | Both exit 0; user README retained. Install created 124 files, 680,434 bytes excluding the 22-byte README. [Record](../evidence/agtoosa-install-update.json) |
| Doctor after install/update | Exit 1 for expected unpopulated context; reports all 74 core workflow docs present. Does not detect broken helper dependencies. |
| Installed proof verifier | Exit 127 for missing `lib/proof-providers/local-hash.sh`; identical graph passes maintainer verifier. [Reproduction](../evidence/agtoosa-boundary-reproduction.json) |
| Maintainer scenario runner | Exit 0 and writes passing JSON while emitting two missing-definition tracebacks. [Reproduction](../evidence/agtoosa-boundary-reproduction.json) |

Tests used temporary projects and staging directories, with no global installs or source changes. Git status remained clean after verification.

Parent-collected GitHub evidence records a public, non-archived repository with default branch `main`, three open issue records, and release v0.3.63 published 2026-08-24. The five-run recent-actions sample contains **no CI workflow run**, so it cannot establish current CI health. Sources: [metadata](../evidence/agtoosa-metadata.json), [releases](../evidence/agtoosa-releases.json), [issues/PRs](../evidence/agtoosa-open-issues-and-prs.json), [actions](../evidence/agtoosa-recent-actions.json). These are dated snapshots, not ongoing status.

## What actually exists

The Bash entrypoint orchestrates generation, install/update planning, copying/merging, state/lock files, maintenance, registry operations and optional bridges. PowerShell implements some paths and delegates maintenance to Bash. The npm package is a thin Node downloader/launcher. Generated projects receive Markdown workflows, platform prompts/skills, and shell helpers rather than an SDK embedded in the target application.

There are real deterministic controls: ownership-aware update plans, pack digest checks, symlink rejection during apply, transaction preimages, structured Product Truth validation, local evidence hashing, and lifecycle artifact linting. [Apply](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/lib/apply.sh#L404-L455), [transactions](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/lib/transaction.sh#L66-L137).

Spec interviews, task execution, review personas, threat analysis, and most phase transitions remain assistant/human workflows. GitHub synchronization has actual `gh` mutation code, but was not exercised against GitHub. The scenario lab checks files and marker strings, not live assistant reasoning. These are valuable capabilities within their stated limits. [Scenario boundary](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/docs/AgToosa_Behavioral_Conformance.md#L11-L19).

## Eight concrete shortcomings

### 1. Installed advanced helpers are not self-contained — reproduced

The template proof verifier sources `$REPO_ROOT/lib/proof-providers/local-hash.sh`, which is absent after a successful clean install. Scenario and capsule helpers similarly report missing project-local libraries. `--help` exits 0 despite those errors; a real proof invocation exits 127. The doctor checks document inventory rather than executable dependency closure. [Proof source](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/template/Docs/agtoosa-proof-verify.sh#L26-L29).

**Successor:** ship a complete versioned core package; execute every exposed command from an installed artifact outside the source checkout before release.

### 2. Artifact validation is weaker than approval or execution proof

The lifecycle verifier checks an approval heading, EARS keywords, a threat-model/STRIDE substring, AC-ID references, and RED-evidence text. It does not authenticate a human approval or establish that tests executed. Strict mode can promote warnings but cannot make these markers authentic. [Checks](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/docs/agtoosa-verify.sh#L315-L383).

Separately, a proof graph containing one story node and no edges passes and prints `snapshot_ok=1` without a snapshot. This conforms to its permissive schema; it does not establish delivery evidence completeness. [Provider](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/lib/proof-providers/local-hash.sh#L101-L127).

**Successor:** separate presence, integrity, execution, approval, and completeness states; bind command receipts to revisions and declared acceptance criteria.

### 3. Project management relies on mutable Markdown conventions

Master-Plan combines charter, cycle, tasks, backlog, blockers and logs. The verifier discovers stories through exact headings and three-digit `DEV-` regular expressions. This is readable but brittle for renamed headings, larger namespaces, concurrent edits, and consistent transitions. [Template](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/template/Docs/Master-Plan.md#L28-L85), [parser](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/docs/agtoosa-verify.sh#L281-L306). Open [issue #166](https://github.com/sky2464/AgToosa/issues/166) reports Master-Plan rows not reflecting merged PRs; that report was not independently reconstructed.

**Successor:** use typed entities, validated transitions and concurrency checks; produce Markdown views and imports around explicit authority boundaries.

### 4. Installation has multiple runtime and distribution layers

The npm wrapper requires Node, Bash and tar, rejects native Windows, and fetches the GitHub tag archive on each invocation. It screens member paths but does not verify a release digest. The README’s recommended Bash bootstrap executes the moving `main` bootstrap before requesting a pinned release. This is a reproducibility and operational complexity issue, not evidence of compromise. [Wrapper](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/packaging/npm/bin/agtoosa.js#L43-L76), [install command](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/README.md#L15-L29).

**Successor:** one verified distribution artifact per platform, dependable offline reuse, explicit versioning, and a minimal project initialization footprint.

### 5. Adapter and mirror duplication raises maintenance cost

Twenty commands across six targets, separate Codex skills/prompts, mirrored workflow documentation, Bash/PowerShell inventories and ownership-specific copy paths create many places for drift. A one-platform install still produces 124 files. This measurement is disk footprint, not an assertion that every file enters model context. [Codex inventory](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/lib/config.sh#L224-L263), [copy paths](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/lib/install.sh#L395-L449).

**Successor:** generate thin adapters from one command contract; keep runtime behavior outside duplicated prompt bodies.

### 6. Green static tests leave important behavior unchecked

The fast CI filter selects 40 tests and fixes claim-validation time to July 14. Current-date validation passed separately, but fixed historical time will not detect later natural expiry. Open [issue #168](https://github.com/sky2464/AgToosa/issues/168) also questions the filter; its reported smoke counts were not independently reproduced. [CI](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/.github/workflows/ci.yml#L107-L120).

The scenario runner reads `scenarios/...` while definitions live under `data/scenarios/...`; its intermediate errors do not prevent final success. Its test checks exit status and output JSON, so misses the tracebacks. [Runner](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/docs/agtoosa-scenario-run.sh#L67-L85), [test](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/tests/agtoosa.bats#L14916-L14930).

**Successor:** distinguish deterministic fixtures from dated freshness checks and live adapter evidence; test error propagation and installed workflows.

### 7. Interview ceremony can override useful autonomy

Full specs require at least two validation questions; quick specs require one, unless assumptions are explicitly accepted after a research summary. This can add friction even to sufficiently specified work. The same document invokes “≥80%” confidence without a calibration procedure. [Interview contract](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/template/Docs/AgToosa_Spec.md#L61-L91).

**Successor:** ask for missing consequential decisions; treat numerical confidence as a measured quantity only when calibrated.

### 8. Scientific tooling remains largely guidance

The metrics kit explicitly collects nothing and is documentary. Executable stats count event/log categories; the proof graph has evidence-oriented nodes, not code/document knowledge entities. No implemented semantic indexing, uncertainty estimation, or mathematical scheduling engine was found in inspected runtime paths. [Metrics](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/docs/AgToosa_MetricsKit.md#L1-L19), [stats](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/docs/agtoosa-verify.sh#L186-L215), [graph types](https://github.com/sky2464/AgToosa/blob/04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197/data/contracts/proof-graph-v1.schema.json#L23-L28).

**Successor:** start with dependency DAGs, cycle detection, reproducible experiment records, measured cycle times and uncertainty intervals. Evaluate benefits against a baseline before promising productivity gains.

## Preserve and change

Preserve repository ownership, scope/spec discipline, acceptance-to-evidence links, explicit enforcement labels, Product Truth contracts, project-document preservation, plan-before-apply, and rollback concepts. Preserve a clear distinction between derived knowledge and authoritative approvals/evidence.

Build the successor as a separate product with a first-party core, small project config, thin adapters and optional integrations. A knowledge graph should be first-party: the reference tool is a capability reference, not a dependency or copied engine. Freshness/coverage should be visible; missing graph data should fall back to direct source inspection rather than block ordinary work.

The strongest first milestone is reliable clean install → project/task creation → evidence-bound execution → status/update across one adapter, followed by a second adapter demonstrating genuine portability. Advanced graph and statistical modules should earn their complexity through measured usefulness.

## Verification limitations

No full 1,302-test run, native Windows install, fresh npm/Homebrew distribution install, live assistant scenario, external GitHub mutation, deployment, security audit, or productivity benchmark was performed. Same-version refresh is not an old-version migration test. Findings above separate reproduced failures, source-level limitations, repository issue reports and successor proposals.
