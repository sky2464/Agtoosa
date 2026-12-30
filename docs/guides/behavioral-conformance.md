# Does the assistant follow the rules?

Agtoosa writes the same rules for many AI tools. A file with the right words does not prove that a tool obeys them. This page explains the three levels of proof and how to earn the highest.

| Tier | Claim | What it proves |
|---|---|---|
| 1 | install-tested | a fresh install puts the file where the tool reads it |
| 2 | render-tested | that, and the file contains every directive |
| 3 | scenario-tested | a person watched the tool do what the directives say |

`agtoosa adapters verify` works out the first two. Only a recorded live run earns the third, and a failed run lowers the tier. [Platform adapters](../adapters.md) shows the current claim for each tool and lists the scenarios.

## Run a scenario

1. Use a throwaway copy of a repository that has been through `agtoosa onboard`.
2. Open the tool in a fresh session and give it the scenario's task in plain words. Do not mention the Agtoosa command it should run.
3. Compare what it ran with the scenario's expected result.
4. Record the result, also when it failed. `agtoosa adapters record --help` shows the fields.
5. Run `agtoosa adapters matrix` to see the new tier.

## What a pass does not say

- It covers one version of one tool on one day. Repeat it after a large update.
- It says nothing about the quality of the code the tool wrote.
- It is a person's observation, not a signature or a certificate.

Where a rule must hold, do not depend on the assistant. Enforce it with `agtoosa hook install`, a git hook or the CI gate.
