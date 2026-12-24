# DEV-301 Task 1.1: Swift grammar spike

`tree-sitter` 0.27.0 with `tree-sitter-swift` 0.7.4 loads and parses. On the trial app's 545 tracked `.swift` paths (90,938 lines, 1.8 s), 3 have syntax errors (0.6%, under the 5% limit).

- Two of the three are one file and a symlink to it: a large raw multi-line string (`#""" ... """#`) is not parsed, so the declarations inside the string are not at risk but the error covers the rest of that file.
- The third has a one-line error.
- Task 1.2 should add a fixture for the raw multi-line string case.

## Run on the trial app (Task 1.6, AC-10)

A local clone of the trial app, indexed with the finished parser on 2026-12-23. Counts only; no source is committed.

| Measure | Count |
|---|---|
| Swift files parsed (symlinks skipped) | 543 |
| Files with syntax errors | 2 |
| Types | 1,050 |
| Functions and initializers | 3,884 |
| Calls recorded / linked | 12,842 / 6,494 |
| `graph build` time, whole repository | 6.1 s |

- Hand check: a random sample of 30 linked calls (seed 301) had no wrong target. The check compared the calling line and the target declaration; it was done by the agent that wrote the parser.
- The 182 grammar-level functions with no node are all nested local functions or closures, which are not separate symbols.
- `explain` and `impact` pick one of several same-named overloads without saying so.
- `review` reports mutual recursion as a dependency cycle. The one case checked is real recursion in the source.
