# Ag2sa research dossier — 2026-09-14

**Recommendation:** build a small new core with selective migration, one installation and separate authority for project records, execution evidence and derived knowledge. Keep the existing projects available until the successor proves a better complete workflow.

Start with [the recommendation](RECOMMENDATION.md). For mathematical/scientific methods and evaluation design, read [SCIENTIFIC-METHOD.md](SCIENTIFIC-METHOD.md).

| Repository | Pinned source | Local review | Snapshot folder |
|---|---|---|---|
| sky2464/Agtoosa2 | `a358dd965747acd0b1aee0a85e3ca6cdab143d14` | [Review](reviews/agtoosa2.md) | [Source](repositories/agtoosa2/README.md) |
| sky2464/AgToosa | `04e5ebc09ef1ca2e730cdb586fcfa0a8c53ae197` | [Review](reviews/agtoosa.md) | [Source](repositories/agtoosa/README.md) |
| github/spec-kit | `d848fb4e18f44640ad6b42e60a280551ee90cdce` | [Review](reviews/spec-kit.md) | [Source](repositories/spec-kit/README.md) |
| the reference tool-Labs/reftool | `fe66389083369c3159aa391117185c8f58b4d07c` | [Review](reviews/reftool.md) | [Source](repositories/reftool/README.md) |

All four sources were shallow-cloned from their GitHub default branches. the reference tool's default branch is `v8`. These are fixed research snapshots, not full history mirrors. The sources remain separate repositories; no successor source code or upstream changes were created. Research scripts operate on temporary fixtures.

**Observed verification**

| Project | Run | Result | Important limit |
|---|---|---|---|
| Agtoosa2 | Full supplied pytest suite | 258 passed | Additional probes expose completion/indexing/benchmark gaps despite the green suite |
| AgToosa | Fast test script and current-date Product Truth | 12 Product Truth + 40 selected generator tests passed | Full Bats suite not run; installed proof helper failed in a separate temporary-project probe |
| Spec Kit | Selected workflow/install/integration/security suites | 1,343 passed | Scoped suite; no actual coding-agent run; local gate/resume smoke succeeded |
| the reference tool | Selected extraction/cache/query/incremental suites | 157 passed, 2 skipped | Optional Leiden absent; initial environment setup failures resolved; separate probes found three defects |

These numbers reflect different suites and cannot rank quality. Detailed commands, scope and limitations are in each review. Claims are labeled as reproduced observations, source-level findings, publisher claims, or proposals. There was no paid LLM benchmark, external issue posting, deployment or exhaustive security audit.

**Saved evidence**

- [Source manifest](source-manifest.json): source commit/date/branch, local path and tracked-file inventory.
- `evidence/<project>-metadata.json`, `-releases.json`, `-open-issues-and-prs.json`, `-recent-actions.json`: GitHub API snapshots. Issues are reports, not validated findings. Action samples may concern other commits and require head/status inspection before interpretation.
- [Agtoosa2 probes](evidence/agtoosa2-probes.json), [probe script](evidence/agtoosa2-probes.py), [pytest log](evidence/agtoosa2-pytest.txt).
- [AgToosa installation](evidence/agtoosa-install-update.json), [boundary reproductions](evidence/agtoosa-boundary-reproduction.json), [fast test log](evidence/agtoosa-test-fast.log).
- [Spec Kit tests](evidence/spec-kit-tests.log), [CLI workflow smoke](evidence/spec-kit-smoke.log), [source excerpts](evidence/spec-kit-source-excerpts.log).
- [the reference tool corrected tests](evidence/reftool-tests-corrected.log), [probes](evidence/reftool-probes.log), [probe script](evidence/reftool-probes.py).
- [Additional primary sources](SCIENTIFIC-METHOD.md): SQLite, Hypothesis, TLA+ and SWE-bench documentation, accessed during this review.

The isolated `evidence/reftool-venv/` is a disposable test environment, not part of the research conclusions or product source. A local ignore file excludes environments and caches from any future parent-repository commit. Existing source licenses/notices remain in their snapshots. No memory files were changed.

**Boundaries and next decision**

This dossier completes the requested local research and architectural recommendation. It does not approve a product specification, change the existing roadmaps, or start implementation. The proposed direction retains the previously recorded first-party graph ownership and automatic source fallback preferences. Where this recommendation narrows initial language certification, it explicitly calls out the proposed scope change. Approval of an implementation specification would be a separate decision.
