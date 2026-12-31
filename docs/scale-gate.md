# Graph scale gate (DEV-382)

Run from the repository root. Use the first command on the baseline checkout and
the second on the candidate, keeping both files in the same location. Use a
quiet machine, the same interpreter, filesystem, optional packages and power
settings. No network, project index or additional dependencies are required.

```sh
python -m agtoosa.benchmark.scale_gate run baseline.json
python -m agtoosa.benchmark.scale_gate run candidate.json
python -m agtoosa.benchmark.scale_gate compare baseline.json candidate.json --threshold 10
```

Output files must be new. The default requires all three sizes. For a quicker
check insert `--scale small` before both `run` and `compare`; a single-size
report cannot pass the full gate. Other choices are `medium` and `enterprise`.

- Exit 0: a complete report was written, or all candidate metrics passed.
- Exit 1 on comparison: at least one metric increased by more than the
  allowed integer percentage (default 10, equality passes). Each failing
  scale and metric is printed with both values.
- Exit 2: invalid input or failed validation. Missing sizes, missing or
  nonpositive integer measurements, duplicate fields and incompatible
  contracts fail closed. Both reports must match the running command's
  workload version, sizes, query count, Python implementation/version, OS
  family, architecture and SQLite version. This does not identify physical
  hardware or detect competing load.

## Workload and interpretation

Each size uses a new temporary directory and SQLite database. Each numbered
Python file contains eight uniquely named functions in a local call chain.
The timer excludes fixture generation and database setup. It covers a clean
ParserEngine index, then a normal incremental scan after renaming the first
function and changing its caller. File and function counts and the first
symbol are checked after both operations. The old symbol must disappear.
The query metric is the median of 31 evenly spaced, checked GraphStore
name lookups after refresh, including connection and result checking.

Times in JSON are nanoseconds. Peak bytes are Python allocations tracked by
tracemalloc across indexing, refresh and checks, not process RSS or native
SQLite memory. Tracing adds overhead and must not already be active.
Change the contract version if the workload or measurement protocol changes.

## Example observations, not performance guarantees

One separate process per size, using `nice -n 15 python -m agtoosa.benchmark.scale_gate --scale small run small.json`
and the corresponding size and filename for each row. Apple M4, 10 CPU cores,
16 GiB RAM, Darwin arm64, CPython 3.12.14, SQLite 3.53.1, concurrent local work.

| Profile | Files | Functions | Index (s) | Refresh (s) | Median query (ms) | Peak bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| small | 25 | 200 | 0.715 | 0.073 | 0.645 | 15,142,842 |
| medium | 500 | 4,000 | 3.297 | 0.995 | 1.016 | 24,399,474 |
| enterprise | 5,000 | 40,000 | 28.125 | 18.587 | 5.853 | 134,186,340 |

These are single observations, not a cross-machine baseline. The synthetic
files do not simulate cross-module fan-out, mixed languages or concurrent
readers. Repeat unexpected differences on an idle machine before attributing
a regression to a code change.
