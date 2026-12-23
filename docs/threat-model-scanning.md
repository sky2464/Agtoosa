# Threat model: scanning untrusted repositories (DEV-284)

The scanner reads a repository it does not own and turns it into graph nodes. Anything in that repository is hostile input.

| Threat | Control |
|---|---|
| The scan runs the target's code (setup.py, conftest, postinstall, hooks) | The scanner only opens files for reading and parses text. It never imports, builds, installs or calls a package manager in the target. |
| Git hooks, filters or helper protocols run during clone or pull | `agtoosa.security.safe_git`: `core.hooksPath` is the null device, filters and fsmonitor are off, only https and ssh are allowed, submodules are not fetched, inherited `GIT_*` variables are dropped, prompts are disabled. |
| Symlink, `..` path or loop escapes the workspace | `os.walk` does not follow links; files are checked with `lstat`; resolved paths must stay inside the root; a federation schema path inside a scanned repo must too. Skips are counted as `symlink` or `path_escape`. |
| Devices, FIFOs, sockets block or leak | Only regular files are opened (`special_file`). Opens use `O_NOFOLLOW` and `O_NONBLOCK`. |
| Huge files, huge trees, slow trees | `ScanLimits`: file size, total bytes, file count, depth and seconds. Defaults can be changed with `AGTOOSA_SCAN_MAX_FILE_BYTES`, `_MAX_TOTAL_BYTES`, `_MAX_FILES`, `_MAX_DEPTH`, `_MAX_SECONDS`. A hit stops the scan and `ScanReport.truncated` names the limit. |
| Binary blobs | A NUL byte in the first 4 KB skips the file (`binary`). |
| Secrets and PII reach the graph, a report or a model | Credential files are skipped by name; text is passed through `redact_secrets` before storage and before `mark_scan_content` hands it to an agent. |
| Prompt injection in comments or docs | `mark_scan_content` fences text as data with `core/untrusted.quote_for_prompt` (see `docs/untrusted-input.md`). This lowers risk and does not prove a model will ignore it. |
| Clone URL points at an internal service (SSRF) | `check_clone_url` accepts https and ssh only, refuses credentials in the URL, and refuses any host that resolves to a private, loopback, link-local, reserved or multicast address. `allowed_hosts` pins hosts. |

## Remaining gaps (not claimed as covered)

1. DNS can answer differently between our check and git's own lookup (rebinding). Pin `allowed_hosts` when that matters.
2. Redaction is pattern based; unknown secret formats pass through.
3. Parsers run in-process: a parser bug on malformed input is a crash or hang risk, bounded by the time and size limits, not by a sandbox.
4. A file can change between the `lstat` check and the read (time-of-check/time-of-use) when something else writes the tree during a scan.
