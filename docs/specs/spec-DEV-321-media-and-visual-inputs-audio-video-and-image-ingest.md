# DEV-321: Media and visual inputs: audio, video and image ingest

> **Cycle:** DEV-321  
> **Status:** Build-ready  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Track is product; IDs DEV-320..DEV-324 are the next free numbers (DEV-319 already exists).
- Zero-dependency core (`project.dependencies = []`) and the tier rules in `agtoosa/review/intelligence.py` bind every task: new heavy code sits behind an optional extra and Tier 2 never imports Tier 1.
- Provenance already exists as `EXTRACTED`/`INFERRED` in `agtoosa/core/model.py` and `agtoosa/semantic/guard.py`; specs reuse it rather than adding a new scheme.
- `agtoosa/parser/multimodal/optional_adapters.py` (DEV-067) already reads PDF, image OCR (tesseract) and audio (.mp3/.wav via local faster-whisper, never downloading weights).
- Missing: video files, more audio formats, and image meaning beyond OCR text.
- Results carry engine provenance through `ENGINES` and time anchors like `#t=start-end`.

### Asked and answered

- **Q1**: How should the five gap categories map to specs? — **Answer:** 5 specs, drop hosted connectors (Sentry/Jira-style ticket ingest is out of scope as non-local).
- **Q2**: Which math should be pinned for communities and path confidence? — **Answer:** Leiden refinement on the existing modularity Q; path confidence = minimum edge confidence (weakest hop), stdlib only.

### Assumptions

- Video = extract the audio track with a local `ffmpeg` binary, then reuse `read_audio`; keyframes become image sections at a fixed interval (default 30 s).
- The semantic pass over images uses the calling assistant via MCP (agent fills a caption request); no API key in the engine, and no network unless configured.
- Every media-derived node is tagged INFERRED, never EXTRACTED.
- Out of scope: hosted ticket/incident connectors and any cloud service.

## 1. Goal Contract

- Outcome: Bring audio, video and images into the graph as first-class nodes through optional local adapters, with the assistant model as the semantic pass.
- Success proof: `python -m pytest tests/test_media_adapters.py -q` passes, with `ffmpeg`/`faster_whisper` present and absent.

## 2. Acceptance Criteria

- **AC-1**: `.mp4`, `.mov`, `.webm`, `.mkv` produce timestamped transcript sections (`#t=`) when `ffmpeg` and the `audio` extra are present; otherwise an `unsupported` result naming what is missing.
- **AC-2**: `adapter_status()` lists, and a test transcribes, the audio extensions `.m4a`, `.flac`, `.ogg`.
- **AC-3**: Images get an optional caption section through an MCP `caption_request`/`caption_submit` round-trip; captions are stored with engine provenance `assistant`.
- **AC-4**: All media-derived nodes and edges are INFERRED and pass through secret redaction in `agtoosa/core/security.py`.
- **AC-5**: `tests/test_distribution.py` still sees `project.dependencies = []`, and a file over the 2 GB limit returns an `unsupported` result whose message names the limit.

## 3. Tasks

- [x] **Task 2.1**: Do: add a `video` adapter that shells out to `ffmpeg` with a fixed argument list (no shell) and reuses `read_audio`. Change only: `agtoosa/parser/multimodal/optional_adapters.py`, `tests/test_media_adapters.py`. Leave alone: PDF and OCR readers. Test: present/absent ffmpeg. Done when: `python -m pytest tests/test_media_adapters.py -q` passes. (AC-1, AC-2, AC-5)
- [x] **Task 2.2**: Do: add keyframe image sections and the MCP caption round-trip. Change only: `agtoosa/parser/multimodal/derived.py`, `agtoosa/mcp/server.py`, `tests/test_media_captions.py`. Leave alone: MCP tool names that already exist. Test: caption stored as INFERRED with redaction. Done when: `python -m pytest tests/test_media_captions.py -q` passes. (AC-3, AC-4)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| engine -> ffmpeg subprocess | Tampering/EoP via crafted filename | argv list, no shell, path inside workspace check |
| media file -> parser | DoS via huge or long file | size and duration limits |
| MCP caption -> graph | Spoofed or secret-bearing caption | INFERRED tag, redaction, length cap |
| model cache | Info disclosure via network | `local_files_only`, no implicit download |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | structured run log with seed and engine provenance |
| all boundaries | Information disclosure | redaction and workspace-boundary checks |
| all boundaries | Denial of service | size, duration and timeout limits |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell, no setuid |

## Observability

- Each adapter run logs one structured line (adapter, file path relative to workspace, status, duration_ms), never content, secrets or PII; failures are counted in `agtoosa doctor` output.

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/parser/multimodal/optional_adapters.py`: `read_audio`, `read_image`, `AdapterSpec`
  - Called by: `cmd_content` in `agtoosa/cli/knowledge_cmds.py`, `read_content` in `agtoosa/parser/multimodal/office_reader.py`
  - Tests: `test_status_reflects_actual_importability` in `tests/test_optional_adapters.py`, `test_optional_adapters` in `tests/test_verified_parser_a.py`
- `agtoosa/cli/graph_cmd.py`: `cmd_graph_drift_visual`, `cmd_ingest`, `cmd_extract_semantic`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_cmd_graph_embeddings_build_10` in `tests/test_verified_cli_b.py`, `test_cmd_extract_semantic_24` in `tests/test_verified_cli_b.py`
- `agtoosa/graph/visual_drift.py`: `VisualDriftDetector`, `detect_drift`, `__init__`
  - Called by: `cmd_graph_drift_visual` in `agtoosa/cli/graph_cmd.py`
  - Tests: `test_visual_drift_detector_ghost_and_mismatch` in `tests/test_multimodal_drift.py`, `test_slice_wiki_and_drift` in `tests/test_verified_graph_a.py`
- `agtoosa/core/model.py`: `EvidenceClass`, `Node`, `NodeType`
  - Called by: `_index_namespaced` in `agtoosa/federation/manager.py`, `parse_openapi` in `agtoosa/federation/schema_parser.py`, `parse_protobuf` in `agtoosa/federation/schema_parser.py` and 63 more
  - Tests: `_story` in `tests/test_ag2sa_regressions.py`, `test_ambiguous_story_name_is_not_guessed` in `tests/test_ag2sa_regressions.py`, `test_strict_resolution_refuses_ambiguity` in `tests/test_ag2sa_regressions.py` and 115 more
- `agtoosa/parser/grammar_adapters.py`: `parse_class_like`, `_first`, `parse_js_ts_declarations`
  - Called by: `parse` in `agtoosa/parser/js_ts_parser.py`, `parse` in `agtoosa/parser/polyglot_parser.py`, `_parse_sql` in `agtoosa/parser/polyglot_parser.py` and 2 more
  - Tests: `test_ts_unavailable_reports_regex` in `tests/test_grammar_adapters.py`, `test_ts_methods_qualified_nested_owned_and_no_ghosts` in `tests/test_grammar_adapters.py`, `test_js_and_tsx_parse_with_matching_grammar` in `tests/test_grammar_adapters.py` and 14 more

## Approval

- 2026-12-25: approved by Navid (spec d8483c57d537), recorded by an agent
