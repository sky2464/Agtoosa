# Trust for teams: what holds today

Read this before a team relies on Agtoosa. It separates what the software enforces from what it only asks an assistant to do, and from what does not exist.

## Who enforces what

| Control | Enforced by | Details |
|---|---|---|
| Layer rules and dependency cycles | `agtoosa review --strict`, git hooks, CI | CI is the only one a person cannot skip locally |
| Changed code belongs to an approved spec | the drift gate, in the same commands | [spec drift](../spec-drift.md) |
| Criteria proven before a story ships | `agtoosa ship DEV-n --release` | refuses on open tasks or unproven criteria |
| Paths, commands and hosts an agent may use | the Claude Code hook | advice only in every other tool; see [policy](../policy.md) |
| Packs match their published hash | `agtoosa registry install` | [pack authoring](../registry-pack-authoring.md) |
| Secrets removed from the graph and from review prompts | the software, by pattern | finds known formats, not every secret |
| A signed approval by a person | the policy, when `approvals.require_signature` is on | off by default |
| Test first, threat model, second-model review | nobody | the workflow asks for them; a person has to check |

## Before a public launch

Run `agtoosa ship all --readiness`. It checks what a stranger needs to trust the project: a README whose links work, a license, a way to report a security problem, a changelog, matching version numbers, no committed secret files and an intact plan. Missing must-haves make it exit 1. Support page, contributor guide, code of conduct, issue template, CI, release tag and a clean working tree only warn. It does not run the tests or the architecture gate, so run those too.

## Before a team depends on it

- Make the CI gate a required check on the default branch.
- Pin Agtoosa to a release, and to a commit in GitHub Actions.
- Decide whether approvals need a signature, and who holds the key.
- Read the threat models for [approvals](../threat-model-approvals.md) and [scanning](../threat-model-scanning.md).
- Name the person who handles security reports.

## Not promised

- No support contract or response time.
- No sandbox. The hook is a guard rail, and an agent's shell runs with your permissions.
- No compliance certificate. `agtoosa compliance` and `agtoosa attest` produce records for your own review.
- No replacement for your CI, legal or security review.

A control moves up this page only when a shipped story carries evidence for it.
