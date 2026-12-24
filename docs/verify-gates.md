# Verifier gates (DEV-232)

`agtoosa verify [gate...] [--format text|json|sarif|markdown] [-o FILE] [--strict]` runs a numbered suite.
Each gate runs alone by name or number. Exit codes follow [exit-codes.md](exit-codes.md).

| # | Gate | Fails when |
|---|---|---|
| 1 | `plan` | The Master-Plan links a spec file that does not exist |
| 2 | `drift` | A spec marked Build-ready or In progress has a forged or damaged approval record, or has no valid signed approval while the policy requires one (DEV-243, DEV-311) |
| 3 | `evidence` | A Done story at an assurance level that needs evidence has unproven criteria (DEV-217) |
| 4 | `fingerprints` | A file cited with `agtoosa evidence run ... --cite FILE` changed or vanished since the criterion's latest run |
| 5 | `release` | The architecture review is BLOCKED. Needs the graph; skipped in a full run it counts as incomplete (exit 2) |

## Assurance profile

`.agtoosa/evidence.yml` maps an assurance level to the gates it needs. A story's level is its
`> **Assurance:** <level>` spec header, else the `stories` override, else `default`.

```yaml
version: 1
default: basic
levels:
  basic: [plan, drift, fingerprints]
  standard: [plan, drift, evidence, fingerprints]
  high: [plan, drift, evidence, fingerprints, release]
stories:
  DEV-217: standard
```

Without the file those defaults apply. The CI example is `docs/examples/agtoosa-verify.yml.example`; this repo runs it
as `.github/workflows/agtoosa-verify.yml`.
