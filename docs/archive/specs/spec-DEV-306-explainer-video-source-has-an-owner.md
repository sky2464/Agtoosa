# DEV-306: Explainer video source has an owner

> **Cycle:** DEV-306  
> **Status:** ✅ Shipped  
> **Type:** story

---

## 1. Goal Contract

- Outcome: The README explainer video, its source and its exported files have one owning spec, so a change in the video folder goes through the same spec check as other code
- Success proof: `tests/test_explainer_video.py` passes, and `agtoosa spec drift` checks video source with no folder exemption

## 2. Acceptance Criteria

- **AC-1**: The video shows these scenes in order: intro, graph, spec, board, optimize, how it fits together, outro; the fit-together scene names scan, spec, context, build and prove
- **AC-2**: The MP4 in `docs/assets` is the same length as the scenes in the source, within half a second
- **AC-3**: The README links the GIF to the MP4, and the video is shorter than the one minute its heading says
- **AC-4**: `agtoosa spec drift` checks changes to the video source, with no exemption for the folder in `docs/spec-drift.json`

## 3. Tasks

- [x] **Task 1.1**: Name the video source as owned by this spec: `video/src/Explainer.tsx`, `video/src/Root.tsx`, `video/src/index.ts`, `video/src/theme.ts` and `video/remotion.config.ts`
- [x] **Task 1.2**: Prove the four criteria in `tests/test_explainer_video.py` (AC-1, AC-2, AC-3, AC-4)
- [x] **Task 1.3**: Remove the `video/*` entry from `docs/spec-drift.json` (AC-4)

## 4. Dependencies

- None recorded.

## Evidence

- 2026-12-24: `tests/test_explainer_video.py` covers AC-1 to AC-4 (PR #242)

## Approval

- 2026-12-24: approved by Navid, who confirmed in chat that the signing commands were run on their Mac
