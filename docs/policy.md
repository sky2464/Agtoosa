# Policy-as-code (DEV-237)

`.agtoosa/policy.yml` is the one versioned contract for what agents may touch, run, reach and approve.
Create it with `agtoosa policy init`, inspect it with `agtoosa policy show`, and test a planned action with
`agtoosa policy check path|command|tool|network <value>` (exit 2 when denied).

```yaml
version: 1
paths:
  deny: [".env", ".env.*", "**/*.pem", "secrets/**"]   # globs, relative to the workspace
  allow: [src/**, docs/**]                              # optional: when set, writes elsewhere are denied
tools:
  deny: [WebSearch]                                     # tool names
commands:
  deny: ["curl *", "git push *"]                        # matched anywhere in a Bash command
network:
  allow_hosts: [github.com, "*.pypi.org"]               # when set, other hosts named in commands or fetches are denied
secrets:
  block_in_content: true                                # block writes that contain secrets
approvals:
  require_human: [ship]
  require_signature: false                             # true: specs need a signed approval before they are built or shipped
  refuse_agent: false                                  # true: the same, and dispatch refuses approvals recorded as made by an agent
```

The policy file and `.agtoosa/approvals/` are protected: the hook refuses agent writes to them
(`protected_state`). A malformed policy makes the hook deny Bash and file writes (`policy_invalid`) rather than
silently turning enforcement off. Older files migrate with `agtoosa policy migrate` (a `.bak` is kept); a file
from a newer AgToosa is refused.

## Enforced vs advisory, per platform

| Rule | Claude Code (hook installed) | Other hosts (Codex, Gemini, Cursor, ...) |
|---|---|---|
| `paths.deny` / `paths.allow` on writes | Enforced by `agtoosa hook pre-tool-use` | Advisory (instructed) |
| `tools.deny` | Enforced for Bash, Write, Edit, MultiEdit, NotebookEdit, WebFetch, WebSearch | Advisory |
| `commands.deny` | Enforced | Advisory |
| `network.allow_hosts` | Enforced for hosts visible in the command or fetch URL | Advisory |
| `secrets.block_in_content` | Enforced on writes | Advisory |
| `approvals.require_human` | Enforced by the CLI on every host (TTY identity check for deploy, maintenance, checkpoints, overrides and protected memory; spec approvals are covered by the next row) | Enforced by the CLI |
| `approvals.require_signature` | Off by default. When true, `build`, dispatch, `ship`, `verify` and Studio refuse a spec without a valid signed approval | Enforced by the CLI |
| `approvals.refuse_agent` | Enforced by the CLI on every host: dispatch refuses a spec approval whose signed record says it was made by an agent | Enforced by the CLI |

A signed approval is optional unless a project turns it on (DEV-311). Without it, `agtoosa spec approve` still
checks the spec and marks it Build-ready, and an agent may run it; a forged or damaged approval record still
stops the work. `.agtoosa/` is normally not committed, so a fresh clone or a CI job has no policy file and does not require a
signature. A git worktree follows its main checkout.

Not covered anywhere: reads, network calls made inside a script an agent runs, and anything a process
running as the same OS user does outside the hook. See [threat-model-approvals.md](threat-model-approvals.md).
