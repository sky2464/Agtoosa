# DEV-269: Connect documented installer scripts so health reports zero isolated nodes

> **Cycle:** DEV-269  
> **Status:** Build-ready  
> **Type:** story

---

## Problem Statement

`agtoosa graph report` currently reports Grade C (76/100). The scorecard deducts 4 points because `install.sh` and `bootstrap.sh` are isolated file nodes. `README.md` references both files in the install instructions, but the Markdown parser only creates `references` edges to Markdown docs, so these documented entrypoints look disconnected while real isolated files would be hidden by an exemption.

---

## 1. Goal Contract

- Outcome: agtoosa graph report reports 0 disconnected/isolated nodes for this repo because README references to install.sh and bootstrap.sh are stored as references edges, raising the health score by 4 points without hiding real isolated code.
- Success proof: tests/test_metrics.py and tests/test_parser.py pass, and a clean agtoosa graph build followed by agtoosa graph report shows Disconnected Nodes: 0 and Grade B (80/100) at the unchanged test verification ratio.

## 2. Acceptance Criteria

- **AC-1**: The Markdown doc parser creates a references edge from a Markdown file node to each existing workspace file whose path appears in that Markdown text, including paths embedded in remote raw-file links such as .../install.sh.
- **AC-2**: agtoosa graph build followed by agtoosa graph report reports Disconnected Nodes: 0 and applies no isolated-node deduction on this repository, while install.sh and bootstrap.sh become connected through README.md.
- **AC-3**: An executable .py file that no Markdown doc, import, call, test or other graph edge references still appears in the isolated count and the report applies the existing deduction.
- **AC-4**: A fixture workspace with two documented executable scripts and one unreferenced executable script reports isolated_count 1 and deducts 2 points for isolation only.

## 3. Tasks

- [x] **Task 1.1**: Extract existing workspace file paths from Markdown text in agtoosa/parser/doc_parser.py, including filename suffixes inside remote raw-file links, and emit references edges only when the target file exists in the workspace.
- [x] **Task 1.2**: Add parser regression tests in tests/test_parser.py for plain paths, backticked paths, remote-layout links ending in install.sh, and missing paths that must not create edges.
- [x] **Task 1.3**: Add scorecard regression coverage in tests/test_metrics.py for referenced and unreferenced executable files.
- [x] **Task 1.4**: Run agtoosa graph build and agtoosa graph report, then record zero isolated nodes and the 4-point score change in the delivered section.

## 4. Dependencies

- None recorded.

## 5. Delivered

- `agtoosa graph build` followed by `agtoosa graph report` reports `Grade: B (80/100)`, `Disconnected Nodes: 0`, `Circular Dependency Chains: 0`, and `Code Units Verified: 31%`.
- The health score moved from 76/100 (Grade C) to 80/100 (Grade B): the 4-point isolated-node deduction was removed because `README.md` now creates `references` edges to `install.sh` and `bootstrap.sh`.
- Tests: `tests/test_parser.py`, `tests/test_metrics.py`, `tests/test_index_publication.py`.

## Approval

- 2026-12-18: approved by Navid (spec a9fa6f04845c)
- 2026-12-18: approved by Navid (spec 1f118be8528d)

## Evidence

- 2026-12-18 Task 1.1: `python -m pytest tests/test_spec_cli.py tests/test_lifecycle.py tests/test_parser.py tests/test_index_publication.py -q` passed (exit 0)
- 2026-12-18 Task 1.2: `python -m pytest tests/test_parser.py -q` passed (exit 0)
- 2026-12-18 Task 1.3: `python -m pytest tests/test_metrics.py -q` passed (exit 0)
- 2026-12-18 Task 1.4: `python -m pytest tests/test_parser.py tests/test_metrics.py tests/test_index_publication.py tests/test_spec_cli.py -q` passed (exit 0)

## Amendments

- 2026-12-18: Record the delivered graph report and 4-point score change after Task 1.4 verification. (after approval; needs re-approval)
