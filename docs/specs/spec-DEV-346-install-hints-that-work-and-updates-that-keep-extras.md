# DEV-346: Install hints that work and updates that keep extras

> **Cycle:** DEV-346  
> **Status:** ✅ Done  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** story

---

## Interview

No interview was held: Navid answered "yes" on 2026-12-30 to fixing both, after `agtoosa graph build` suggested a command that cannot work.

### Found without asking

- `agtoosa graph build`, `agtoosa content` and `agtoosa content --adapters` told people to run `pip install 'agtoosa[...]'`. Agtoosa is published on GitHub only, so that command looks for a package on PyPI that is not ours.
- `agtoosa update` reinstalled from the plain GitHub address, which removes every optional extra.

### Assumptions

These were chosen by Claude, not by Navid, and are easy to change later.

- An extra counts as installed when all of its packages are present. That works the same for uv, pipx and pip.
- The `dev` extra is not kept, because it is for working on Agtoosa itself.
- A downloaded binary and a Homebrew install cannot take extras, so their hint installs a separate copy with uv.

## 1. Goal Contract

- Outcome: every message about a missing optional extra prints a command that works when pasted, and `agtoosa update` leaves the installed extras in place.
- Success proof: `python -m pytest tests/test_install_source.py -q` passes.

## 2. Acceptance Criteria

- **AC-1**: The install hint uses the tool this copy was installed with (uv, pipx or this Python's pip), names the GitHub source, and includes the extras already installed. In an editable checkout it adds the extra to that checkout instead of replacing it.
- **AC-2**: The Swift note of `graph build`, the messages of `agtoosa content` and the list of `agtoosa content --adapters` all print that hint, and none names a package index.
- **AC-3**: `agtoosa update` through uv, pipx or pip reinstalls with every extra whose packages are all present, and says which it keeps. With none, the command is the same as before.

## 3. Tasks

- [x] **Task 1**: Do: work out the install method, extras and command in one place. Change only: `agtoosa/core/install_source.py`, `tests/test_install_source.py`. Leave alone: how a version is chosen (DEV-337). Test: uv, pipx, pip, Homebrew, binary, editable checkout, missing package details. Done when: `python -m pytest tests/test_install_source.py -q` passes. (AC-1)
- [x] **Task 2**: Do: use it in every message and in the update. Change only: `agtoosa/parser/swift_parser.py`, `agtoosa/parser/grammar_adapters.py`, `agtoosa/parser/multimodal/optional_adapters.py`, `agtoosa/parser/multimodal/office_reader.py`, `agtoosa/cli/main.py`, `tests/test_verified_parser_a.py`. Leave alone: the order in which update tries installers. Test: each message, and update with and without extras. Done when: `python -m pytest tests/test_install_source.py tests/test_optional_adapters.py -q` passes. (AC-2, AC-3)
- [x] **Task 3**: Do: document the working command. Change only: `README.md`, `docs/knowledge-coverage.md`, `docs/architecture-map.md`. Leave alone: translated READMEs. Test: none, text only. Done when: no page outside `docs/specs` and `docs/archive` tells people to run `pip install 'agtoosa[...]'`. (AC-2)

## 4. Dependencies

- None. DEV-337 will change which version `agtoosa update` installs and builds on this.

## 5. Evidence

- `tests/test_install_source.py` covers AC-1 to AC-3.
- 2026-12-30, Linux with uv 0.11.32: `uv tool install --force "agtoosa[grammars] @ git+https://github.com/sky2464/Agtoosa.git"` installed the grammars and the Swift parser became available.
