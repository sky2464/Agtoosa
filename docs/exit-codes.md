# Exit codes and machine output (DEV-244, DEV-245)

Commands that take `--format text|json|sarif|markdown` (`review`, `guard`, `refactor dead-code`, `verify`) share one contract:

| Code | Meaning |
|---|---|
| 0 | Complete and clean |
| 1 | A configured blocker was found (an error finding, or a warning under `--strict`) |
| 2 | Required analysis was incomplete. Never 0 |
| 3 | Tool or input failure (no graph, bad arguments, unreadable input) |

Every run carries a **coverage receipt**: files requested, files analyzed, and each file not examined with a reason.
`parse_failure` and `not_indexed` are required, so a file that failed to parse turns an otherwise clean run into exit 2.
`unsupported_language` and `size_limit` are listed but not required unless `--strict-coverage` is passed.
The receipt appears in JSON, markdown and in SARIF (`run.properties.coverageReceipt`, plus one
`toolExecutionNotification` per unexamined item).

SARIF output is 2.1.0 with stable rule ids (`AGT-<CATEGORY>`) and a `partialFingerprints["agtoosaFinding/v1"]`
computed from rule, path and the message with numbers removed, so alerts do not churn when lines shift.
`agtoosa.core.findings.validate_sarif` checks the required properties of what we emit; it is not the full JSON Schema.

Upload to GitHub code scanning: see `docs/examples/agtoosa-verify.yml.example`.
`agtoosa audit` is a report generator (GRAPH_REPORT.md) and is not covered by `--format` yet.
