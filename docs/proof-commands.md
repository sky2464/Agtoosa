# Proof commands: capsule, scenario, proof, drift provider, product truth (DEV-336)

All of them work offline, take `--json`, and check every JSON file against its [contract](contracts.md) before writing it. Exit codes: 0 good, 1 a problem was found, 3 the input could not be used. Each run leaves one line without content in `.agtoosa/commands.jsonl`; `agtoosa doctor` shows commands whose last run failed.

The hashes show that something changed, not who changed it. Someone who can edit both a file and its recorded hash can make them agree; signed approvals (`docs/threat-model-approvals.md`) are the control for that.

## `agtoosa capsule pack|return|verify DEV-n`

`pack` builds the same capsule as `agtoosa handoff` and saves it in `.agtoosa/handoffs/`. `--format markdown` also writes a readable work order with the exact capsule and an empty result inside. `-o` chooses where the export goes. A capsule that would contain a credential is refused.

`return DEV-n RESULT.json` takes the result back. It is refused when the saved capsule changed since it was packed, the result names another capsule, or the import gate finds a problem: files outside the owned ones, a file name that is not a plain path inside the project (such as `src/../x`), too many files, a criterion without evidence, a verify command that failed or did not run, or a credential. It is also refused when the story's tasks, criteria, owned files or verify commands changed after packing; pack it again. Nothing is written then. An accepted result is kept with its SHA-256.

`verify DEV-n` recomputes the hashes of every saved capsule and of the accepted result, and runs the gate on that result again.

## `agtoosa scenario run|verify`

`run` runs the scenario corpus against the workspace and writes `.agtoosa/scenarios/run.json`. `--corpus FILE` uses another corpus. `verify` runs the corpus again and fails when the outcome, the corpus or the Agtoosa version differs from the saved run. Both need at least one check that passed and none that failed, so a corpus where everything was skipped exits 1.

| Check | Passes when |
|---|---|
| `state-line` | the project's state line starts with a lifecycle phase |
| `idle-route` | a small temporary project with nothing open is sent to a new spec |
| `next-command` | the next step names a slash command or an `agtoosa` command |
| `skill-says` | the shipped workflow skill contains the markers |
| `rules-installed` | the assistant's rules file holds the current rules block; an assistant that is not installed is skipped |
| `file-contains` | a file in the workspace contains the markers |

A corpus can only name these checks, so running one from elsewhere executes nothing it chose. These checks do not run an AI assistant; `agtoosa adapters record` keeps results from live runs.

## `agtoosa proof verify DEV-n`

Rebuilds the proof graph from the evidence ledger: the story, its criteria, the newest run of each and the files those runs cited with `--cite`. It fails when a cited file changed or is gone, the spec changed after a run, a newest run failed, or nothing was recorded. The result shows file integrity, run results and criterion coverage separately. Criteria without a run are listed but do not fail it unless you add `--strict`, which needs a current passing run for every criterion. The graph goes to `.agtoosa/proof/DEV-n.json`.

## `agtoosa drift assess --provider git-inventory`

Compares git's file list (tracked files, plus new ones git does not ignore) with the frozen baseline and saves `.agtoosa/drift-report.json`. Without `--provider` every file on disk is compared and nothing is saved, as before.

## `agtoosa product-truth check|accept`

`docs/product-truth.json` lists claims about the product. Each names a file, or a symbol as `path:Qualified.name`, and the hash of that text when it was last read:

```json
{"version": 1, "claims": [{"id": "bounded-artifacts", "text": "A file over 5 MB is refused.",
  "kind": "symbol", "target": "agtoosa/core/schema_check.py:read_artifact", "sha256": "<64 hex digits>"}]}
```

`check` finds symbols through the code graph and fails when a claim's code changed or is gone. Read both again, then run `agtoosa product-truth accept ID`, or change the claim. For a new claim, write 64 zeros as the hash and accept it. The check knows only that the code has not moved since then, not that the claim is true.
