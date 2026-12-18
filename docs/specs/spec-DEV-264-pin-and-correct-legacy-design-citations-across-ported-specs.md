# DEV-264: Pin and correct legacy design citations across ported specs

> **Cycle:** DEV-264  
> **Wave:** 5 (see Master-Plan queue)  
> **Status:** Build-ready  
> **Priority:** high  
> **Type:** story

---

## 1. Problem Statement

Twenty-nine specs under `docs/specs/` still carry a stale note claiming the legacy spec is held privately, but `sky2464/AgToosa-legacy` is public and holds the legacy specs under `docs/archived/`. Source lines cite bare names without a repository URL or commit hash, the DEV-233 citation lists the legacy platforms incorrectly, and external references such as conductor, SecToosa and agent-skills have no pinned repository or commit.

## 2. Goal Contract

- Outcome: ported specs carry pinned, accurate AgToosa-legacy citations and no stale note claiming the legacy spec is private, DEV-233 lists the real legacy tiers and seven platforms, and external references are pinned or removed.
- Success proof: a test scans `docs/specs/` and finds no stale note, every `AgToosa-legacy` citation contains the pinned repository URL and commit `3f0ea7a`, and the DEV-233 source line lists the exact tiers and platforms.

## 3. Acceptance Criteria

- **AC-1**: No file under `docs/specs/` contains the stale legacy-spec note.
- **AC-2**: Every ported spec that cites a legacy artifact contains a link to `https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/` plus the exact legacy path.
- **AC-3**: `spec-DEV-233-` lists the tiers `Install-tested`, `Render-tested` and `Scenario-tested` and the seven legacy platforms Cursor, Claude Code, Codex / OpenCode, GitHub Copilot, VS Code, Windsurf and Gemini.
- **AC-4**: Each external reference for conductor, SecToosa or agent-skills either lists a repository URL with a commit hash or is omitted.
- **AC-5**: A test passes that checks the pinned citation format, absent stale notes and the DEV-233 terms.
- **AC-6**: Each spec whose legacy story had no legacy spec file contains a sentence that cites the tracker issue intake and states no legacy spec file exists.

## 4. Tasks

- [x] **Task 1.1**: Replace the stale note in all 29 affected spec files with a pinned legacy link or a tracker-issue-intake note. — _Requirements: AC-1, AC-2, AC-6_
- [x] **Task 1.2**: Normalize the `**Source:**` lines in specs DEV-225 to DEV-242 to pinned legacy links with exact paths. — _Requirements: AC-2_
- [x] **Task 1.3**: Correct the DEV-233 source line, tier names and platform list. — _Requirements: AC-3_
- [x] **Task 1.4**: Pin or remove the conductor, SecToosa and agent-skills external references. — _Requirements: AC-4_
- [x] **Task 1.5**: Add a citation test that scans all spec files. — _Requirements: AC-5_
- [x] **Task 1.6**: Run the spec tests and quality gates. — _Requirements: AC-5_

## 5. Dependencies

DEV-262 defines the pinned legacy format in the Master-Plan reference section.

## Approval

- 2026-12-18: approved by Navid (spec abc9d21c174d)

## Evidence

- 2026-12-18 Task 1.1: `.venv/bin/python -c "from pathlib import Path; specs=list(Path(\"docs/specs\").glob(\"*.md\")); assert not any((\"private \"+\"repository\") in p.read_text() or (\"original \"+\"legacy spec\") in p.read_text() for p in specs); base=\"https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a\"; assert all(f\"docs/archived/spec-DEV-{n}.md\" in next(Path(\"docs/specs\").glob(f\"spec-DEV-{n}-*.md\")).read_text() and base in next(Path(\"docs/specs\").glob(f\"spec-DEV-{n}-*.md\")).read_text() for n in range(180,197)); assert all(\"no spec file for this story\" in next(Path(\"docs/specs\").glob(f\"spec-DEV-{n}-*.md\")).read_text() for n in range(202,225))"` passed (exit 0)
- 2026-12-18 Task 1.2: `.venv/bin/python -c "from pathlib import Path; base=\"https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/\"; assert all(base in next(l for l in next(Path(\"docs/specs\").glob(f\"spec-DEV-{n}-*.md\")).read_text().splitlines() if l.startswith(\"**Source:**\")) for n in range(225,243))"` passed (exit 0)
- 2026-12-18 Task 1.3: `.venv/bin/python -c "from pathlib import Path; t=next(Path(\"docs/specs\").glob(\"spec-DEV-233-*.md\")).read_text(); assert all(x in t for x in (\"Install-tested\",\"Render-tested\",\"Scenario-tested\",\"Cursor\",\"Claude Code\",\"Codex / OpenCode\",\"GitHub Copilot\",\"VS Code\",\"Windsurf\",\"Gemini\")); assert \"plus OpenCode\" not in t"` passed (exit 0)
- 2026-12-18 Task 1.4: `.venv/bin/python -c "from pathlib import Path; specs=[p for p in Path(\"docs/specs\").glob(\"*.md\") if not p.name.startswith(\"spec-DEV-264-\")]; text=\"\n\".join(p.read_text() for p in specs); assert \"conductor\" not in text.lower() and \"sectoosa\" not in text.lower(); assert \"agent-skills\" not in text or \"github.com/addyosmani/agent-skills/tree/1f66d57a5e1b041b11e49a8cdca275aa472f0131\" in text; assert all(\"agent-skills\" not in p.read_text() or \"github.com/addyosmani/agent-skills/tree/1f66d57a5e1b041b11e49a8cdca275aa472f0131\" in p.read_text() for p in specs if p.name != \"spec-DEV-264-pin-and-correct-legacy-design-citations-across-ported-specs.md\")"` passed (exit 0)
- 2026-12-18 Task 1.5: `.venv/bin/python -m pytest tests/test_legacy_citations.py -q` passed (exit 0)
- 2026-12-18 Task 1.6: `.venv/bin/python -m pytest tests/test_legacy_citations.py tests/test_spec_cli.py tests/test_spec_authoring.py -q` passed (exit 0)
