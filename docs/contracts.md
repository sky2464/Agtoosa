# File contracts and the scenario corpus (DEV-335)

Every JSON file Agtoosa exchanges with another tool or agent has a versioned schema in `agtoosa/core/contracts/`, and the installed package contains them. `agtoosa contracts list` names them.

| Contract | Written or printed by |
|---|---|
| `capsule` | `agtoosa handoff DEV-n`, `agtoosa capsule pack DEV-n` |
| `capsule-return` | the agent that did the work; read by `agtoosa import` and `agtoosa capsule return` |
| `capsule-accepted` | `agtoosa import run`, `agtoosa capsule return` |
| `context-compilation` | `agtoosa context explain --json`; also checked before `agtoosa context compile` returns a pack |
| `drift-baseline` | `agtoosa baseline freeze` |
| `drift-report` | `agtoosa drift assess --json`; saved with `--provider` |
| `interchange-manifest`, `interchange-proposal`, `interchange-loss-report` | `agtoosa interchange` |
| `scenario-corpus` | `agtoosa/core/scenarios/corpus-v1.json` |
| `scenario-run` | `agtoosa scenario run` |
| `proof-graph` | `agtoosa proof verify DEV-n` |
| `product-truth` | `docs/product-truth.json`, by hand and with `agtoosa product-truth accept` |

`agtoosa-out/graph.json` keeps its own schema in `docs/schemas/graph.schema.json` and goes through the same checker.

## Writing

The commands above check a document before they write it. If it does not match, nothing is written and the message names the schema and the field, for example `contracts/capsule-v1.schema.json: $.budget.max_files: expected integer`.

## Checking a file

`agtoosa contracts check FILE` recognises the format from the content; `--contract NAME` names it. Without a file it checks everything Agtoosa wrote in this workspace, plus the corpus. `--json` prints the result for a script.

| Exit code | Meaning |
|---|---|
| 0 | every file matches |
| 1 | a file does not match its schema |
| 3 | a file cannot be read, is not JSON, has an unknown format, is larger than 5 MB or is nested deeper than 64 levels |

The `graph.json` of a larger project exceeds 5 MB. `contracts check agtoosa-out/graph.json` refuses it, and a check without a file leaves it out, because it was checked when it was written. The commands that read the graph bundle do not have that limit.

## The checker

`agtoosa/core/schema_check.py` uses only the standard library. It supports these JSON Schema keywords and no others: `type`, `enum`, `const`, `required`, `properties`, `additionalProperties`, `items`, `minItems`, `minimum`, `minLength`, `pattern`, `$ref` (to `#/$defs/` or another contract) and `$defs`.

## Scenario corpus

`corpus-v1.json` holds the two proofs of the older AgToosa, `lifecycle-compass-proof` and `progress-continuation-proof`. A scenario lists checks by name. It never holds a command to run. `agtoosa scenario run` runs them; see [Proof commands](proof-commands.md).
