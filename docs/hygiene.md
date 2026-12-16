# Dependency, structure and compliance checks

All three use the shared output contract (`--format text|json|sarif|markdown`, `-o FILE`, exit codes in `docs/exit-codes.md`).

## `agtoosa deps check [--offline] [--max-major-behind N] [--strict]`
Reads `requirements*.txt`, `pyproject.toml`, `package.json`, `go.mod`, `Cargo.toml`. Freshness comes from PyPI and npm,
advisories from OSV (exact pins only). Results are cached in `.agtoosa/deps-cache.json`. Lookups respect `network.allow_hosts` in
`.agtoosa/policy.yml`. A package that could not be looked up is **unexamined** and the run exits 2; it is never reported clean.
Rules: `AGT-DEPS-VULN` (error), `AGT-DEPS-STALE`, `AGT-DEPS-UNPINNED`, `AGT-DEPS-MANIFEST` (warnings).
Only PyPI and npm report freshness; Go and Cargo get advisory checks only.

## `agtoosa structure init|check`
`.agtoosa/structure.yml` sets each rule to `off`, `warn` or `error`: `max_file_lines`, `max_function_lines`, `max_params`,
`max_nesting`, `forbidden_imports`. Function-level rules apply to Python only; other languages get file length.

## `agtoosa compliance [--stage spec|build|review|ship] [--online]`
Runs a security check per stage and prints one report. Registry lookups are off unless `--online` (cache only by default).
Secrets are matched with the same patterns the hook uses; mark a known test value with `# agtoosa: allow-secret` or list globs in
`.agtoosa/secret-scan-ignore`. A stage with nothing to check is **skipped** and the run exits 2.
This is a heuristic scan, not a substitute for a dedicated secret scanner or SCA service.
