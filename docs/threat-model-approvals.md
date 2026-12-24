# Threat model: approval gates (DEV-243)

An approval is a signed record in `.agtoosa/approvals/<story>.<phase>.json`. It binds the story, the
phase, the SHA-256 of the approvable spec text, the approver, a timestamp and how it was made
(`terminal`, `studio` or `agent`), and is signed with an HMAC key kept in
`~/.config/agtoosa/approval.key` (mode 0600, outside the workspace). Records written before `made_by`
existed still verify with the original signed fields. `approvals.refuse_agent: true` in
`.agtoosa/policy.yml` makes dispatch refuse an approval recorded as made by an agent.

**Rule change (2026-12-24, DEV-311):** a signed spec approval is optional by default. Build, dispatch, ship,
verify and Studio go on without one, so an agent can plan, build and ship a story no person signed. What
still guards a story is the spec quality checks, the tests, the recorded evidence and the architecture
gate. Set `approvals.require_signature: true` in `.agtoosa/policy.yml` to require signatures again; rows
marked *(required)* below apply only then. Deploy, maintenance, checkpoint, override and protected-memory
actions still need a person.

**Rule change (2026-12-18):** spec approval no longer requires a person on a TTY. The CLI can create a
signed spec approval for any caller and resolves the approver name from git user.name or the OS user by
default (`--by NAME` overrides it). The signature and content binding still reject hand-written,
replayed or stale approvals. Deploy, maintenance, checkpoint, override and protected-memory actions
still require a person.

## What is enforced

| Attack | Result |
|---|---|
| Agent runs `agtoosa spec approve` | Allowed by design: creates a signed record bound to the spec content, recorded as `made_by: agent`; the approver defaults to git user.name or the OS user. The Claude Code hook no longer blocks this command. With `approvals.refuse_agent: true`, dispatch refuses that record. |
| Agent edits `made_by` in an approval file | Rejected on read (`bad_signature`): `made_by` is part of the signed payload when present. |
| Agent runs `agtoosa maintenance on`, `deploy`, checkpoint confirm or override approve | Refused: caller must be a person on an interactive TTY with no agent-host marker in the environment. |
| Agent sets or unsets an environment variable | No effect for promotion. Variables can only mark a caller as an agent, never as a human. |
| Agent writes an approval file by hand | Rejected on read (`bad_signature`), whatever the policy says; the hook blocks writes to `.agtoosa/approvals/` with `protected_state`. |
| Agent edits `**Status:**` to `Build-ready` | Allowed by default. *(required)* `build` demands a valid signed record (`no_approval`). |
| Approval for spec v1 reused for v2 | Shown as "changed after it was approved". *(required)* Rejected (`content_changed`). Goal, criteria, task wording and amendments are covered by the hash; status, the approval log, evidence and task ticks are not. |
| Record copied to another story or phase | Rejected (`bad_signature`, the story and phase are signed). |
| Agent edits `.agtoosa/policy.yml` | Blocked by the hook (`protected_state`). |

## Remaining bypasses (not claimed as covered)

1. **Same OS user.** A process running as the user can read `approval.key` and sign its own record,
   or run the CLI under a pseudo-terminal (`script`, `pty`) and clear agent markers. The hook blocks
   the obvious shell routes, but a hook is only a guard on one host (see `docs/policy.md`).
2. **Hosts without hooks.** Only Claude Code `PreToolUse` is wired today. Elsewhere the identity
   check on the CLI is the only barrier.
3. **Key is per user.** Records are verifiable only on the machine that holds the key. CI and teammates
   cannot verify them; shared verification needs asymmetric signatures (follow-up).
4. **`--expedite`.** A deliberate, visible override of the approval check on `build`. It is not an
   approval and is not recorded as one.
5. **Compromised terminal or human.** Out of scope.
6. **The identity check runs inside the process it protects.** Someone who patches the installed package
   can skip it.

## Studio session token (DEV-295)

`graph view --serve` makes a new random token each launch and keeps it in memory. It reaches the page in
the `#token=` fragment of the link Studio prints and opens. Every `POST`, and every `/api/` read that is
not plain graph browsing, needs it.

The token does **not** stop:

- A process that can read the person's terminal, browser or memory, including an agent that started
  Studio itself or can read its output.
- With `--open`, a process that can list running commands may see the link in the browser's launch
  arguments, including another local user on a shared machine. Without `--open`, the link is only printed.
- Anyone who can write the workspace or run commands as the person. They do not need Studio at all.
- Reading the graph. `/` and the graph endpoints stay open, because the page embeds the graph data.

## Studio Approve and Run (DEV-291)

Studio can approve a spec and start an agent run. Both need a cookie that is issued only once, in
exchange for the `session=` code in the link printed by `agtoosa graph view --serve`.

- The code is created only when `approvals.caller_identity()` reports a person, so Studio started by
  an agent is view-only and the two actions return 403.
- The code works once. The cookie is HttpOnly, SameSite=Strict, limited to `/api/studio`, and stops
  working when Studio stops. The Host, Origin and token checks still apply.
- Read-only scan graphs have no actions, and Studio has no merge, release or deploy action.
- Each approve or run request is logged in `.agtoosa/studio-actions.jsonl` without the code.
- Not covered: a process that can read the terminal where the link was printed, or the approval key,
  can act as the person. This is the same residual risk as the command line.
