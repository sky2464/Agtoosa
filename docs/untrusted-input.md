# Untrusted input, SBOM and PII redaction

## Hostile text from pull requests (DEV-246)
Everything the PR comment prints from the repository under review (symbol names, paths, messages, route and topic names) goes
through `core/untrusted`: control and invisible characters removed, length bounded, backticks/pipes/angle brackets neutralised inside
code spans, and mentions, links, images, HTML, headings and issue references neutralised in plain text. `quote_for_prompt` fences
untrusted text as data for a model; `injection_signals` lists suspicious phrases for audit. This lowers risk, it does not prove a model
will ignore an injected instruction.

`agtoosa ci guard`:
* `fork`: detects a fork (or unknown origin, which is treated as a fork) from `$GITHUB_EVENT_PATH` and fails if credentials are in the environment.
* `record --head SHA --base SHA -o FILE` after analysis, then `publish --recorded FILE --head SHA --base SHA` before posting: a changed head, base
  or policy file refuses the publish.
* `ci repair` refuses on a fork or undeterminable PR in CI unless `--maintainer-approved` is passed.

Recommended workflow shape: run analysis in a job with no secrets (`credential_free_env`), upload the result and the record, and publish from a
separate job that re-checks with `guard publish`.

## SBOM (`agtoosa sbom [-o FILE] [--version V]`)
CycloneDX 1.5 JSON from requirements, pyproject, package.json, package-lock.json, poetry.lock, uv.lock, Cargo.toml/lock and go.mod. Lockfile versions
win; a component with no exact version is marked unresolved. Deterministic serial number. `ship --release` writes `docs/releases/sbom-<story>.cdx.json`.
`sbom.validate` checks the required CycloneDX structure; the full JSON schema is not bundled (no dependencies), so run a schema validator in CI for that.

## PII redaction (`agtoosa redact [FILE] [--kind ...]`)
Secrets first, then email, SSN, card (Luhn), IBAN (mod 97), phone and public IPv4. Pattern based: it misses names and addresses, and
dotted version strings like `1.2.3.4` can look like IPs.

## STRIDE and observability in specs
`agtoosa spec analyze DEV-n` flags a spec that touches a trust boundary (HTTP, API, auth, database, uploads, subprocess, third party...) when it has
no `## Threat model (STRIDE)` section, an empty table, a table that misses a STRIDE category, or says nothing about logging, tracing or metrics.
