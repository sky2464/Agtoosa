# Invisible Engineering: decisions and delivery plan

**Decision date:** 2027-01-01. **Next release:** 0.1.7. **Product principle:** Build naturally. Engineer automatically.

The user owns priorities. The assistant interprets ordinary language and handles edits. Agtoosa supplies project facts, applies the project’s rules, checks results and remembers progress. A person should not need to learn slash commands to complete a supported workflow.

## Why this starts with shipping

For v0.1.6 the [main tests](https://github.com/sky2464/Agtoosa/actions/runs/53160056733) took 8m45s including a retry. The [release workflow](https://github.com/sky2464/Agtoosa/actions/runs/53161123995) took 11m18s. Its [Apple Silicon job](https://github.com/sky2464/Agtoosa/actions/runs/53161123995/job/164621751040) waited roughly ten minutes but ran for 31 seconds. The [formula PR](https://github.com/sky2464/Agtoosa/pull/361) was a separate step. This is one observation, not a performance guarantee.

There are two clocks. Returning the terminal after a verified tag push cuts interactive waiting. Staging artifacts alongside CI could cut elapsed publication time, but requires a separate trusted handoff. Never solve either problem by removing a platform or concealing a failure.

## Release contract and traceability

The ten linked specs are the executable plan. The rows below summarize what must be demonstrated, not claims of implementation.

| Story | What a user should be able to rely on |
|---|---|
| [DEV-409](../specs/spec-DEV-409-route-ordinary-project-requests-without-slash-commands.md) | Distinguish edit, bug, optimization, save, defer, explain, status, continue, plan, ship and verify. “Did it publish?” cannot publish. Explicit stop and read-only requests override inferred intent. |
| [DEV-410](../specs/spec-DEV-410-activate-reversible-autopilot-in-new-and-existing-projects.md) | After opt-in to a project, discover its state, build missing graph context, respect project principles and fill only necessary gaps. No global installation on folder open. Auto by default; Guided explains and Manual waits. |
| [DEV-411](../specs/spec-DEV-411-select-a-risk-based-fast-path-for-each-change.md) | Quick for isolated cosmetic work, Standard for localized features, Advanced for shared interfaces or migration planning, Critical for sensitive permissions. Changed scope, unknown impact or incomplete graph coverage escalates. |
| [DEV-412](../specs/spec-DEV-412-complete-a-requested-change-in-one-conversation.md) | One request drives a scoped outcome through policy, host edit, proof and reconciliation. No formal story for trivial work unless policy demands it. A request for a plan ends at the plan. |
| [DEV-413](../specs/spec-DEV-413-refresh-changed-graph-slices-and-reuse-valid-verification-ev.md) | Batch incremental graph updates; reuse only valid equivalent local checks. Never turn absent evidence into a pass or relax independent CI. |
| [DEV-414](../specs/spec-DEV-414-report-outcomes-quietly-with-optional-engineering-detail.md) | Describe the user-visible outcome, evidence limits and one blocker, not internal administration. Guided mode and optional detail explain the decisions. |
| [DEV-415](../specs/spec-DEV-415-hand-off-release-builds-after-a-verified-tag-push.md) | Both ship spellings, explicit all, version checks, confirmed handoff, wait and finish. Keep Windows, Linux, both Mac builds, wheel, sdist, VSIX, checksums, smoke tests and Homebrew verification. |
| [DEV-416](../specs/spec-DEV-416-resume-interrupted-work-across-assistant-sessions.md) | Use a local versioned checkpoint, scoped to the active worktree and revision. Reconcile external actions before retry. Never replay a write on the strength of chat history. |
| [DEV-417](../specs/spec-DEV-417-capture-requested-ideas-and-explain-real-prerequisites.md) | Save requested ideas separately from approved work. Explain why a prerequisite matters, keep independent work moving and preserve deliberate reprioritization. |
| [DEV-418](../specs/spec-DEV-418-benchmark-workflow-friction-and-guard-against-regressions.md) | Test the complete experience against matched baselines. Compare correctness, unnecessary interactions, overhead, repeated work, repository footprint and recovery. |

## Smart interviews prevent scope drift

One request can span several turns. No slash command is necessary, but Autopilot does not replace the planning interview. This applies to /ag-plan, the legacy ag-spec intent and ordinary prompts that call for a full plan or specification.

1. Read the current project principles, roadmap, relevant code, existing specs and prior answers first. State grounded findings and separate them from assumptions. Do not make the user repeat established facts.
2. For an unclear prompt, ask about the intended outcome in everyday language. For a precise prompt, probe what should stay unchanged, how success will be judged or which trade-off matters. Never use prompt length or confidence as permission to skip this step.
3. Ask one short question about one decision, then wait. Offer concise choices only when helpful and accept free text. Reassess the original goal, current project evidence and all previous answers after every reply. If the answer resolves several questions, drop them all. Never prewrite a questionnaire.
4. Stop as soon as the outcome, scope, exclusions, constraints and proof are established and no material decision remains. There is no target, minimum quota or maximum question count. For a clear full spec with no open choices, use a concise scope check unless that scope has already been confirmed. One reply can finish the interview. Do not ask a ceremonial final question.
5. Continue only if the answer could change the plan, implementation, risk or acceptance test. If an answer reveals new material uncertainty, ask about the highest-impact gap next. If no progress is possible, pause with the specific blocker instead of repeating or rephrasing indefinitely. Record explicit acceptance of named assumptions; never assume silence is consent or waive required permissions.
6. Summarize the goal, smallest useful scope, exclusions, affected people, failure cases, security, test evidence and rollout. Resolve conflicts with existing decisions before drafting. Do not write a spec, plan row, task or implementation while the interview is open. Preserve mandatory approval requirements.
7. Carry the answers into criteria and bounded work orders. When the request changes, reopen only the affected decision and amend approved scope before building. Resume from recorded answers after interruption. For a bounded small edit, ask only about a genuine gap. Read-only exploration does not start a planning interview.

Example: “Add CSV export to the customer table” is a clear feature request. If the project has an established export role, state that finding instead of asking who can export. Ask whether the export contains selected rows or every filtered result. If the answer is filtered results, ask how to handle results beyond the current page. If the answer is selected rows, ask what should happen with an empty selection. The distinction changes the tests and prevents a silent expansion of scope. If the first reply already says “all matching records across pages, visible columns only,” skip pagination and column questions. With scope and verification settled, draft the plan.

Release proof: DEV-411 selects the planning path, DEV-412 preserves the interview and scope record, and DEV-418 rejects skipped interviews, invented answers and premature implementation. Count the questions that prevent rework separately from avoidable interruptions.

## A new user's first session

1. “I want a booking app for my clinic.” Inspect existing conventions first. Ask whether the schedule spans multiple clinics, then use the answer to clarify the first booking milestone. Finish the interview before recording the plan; do not repeat it for each later cosmetic edit.
2. “One clinic. Save payments for later.” Continue the scheduling work and record one idea without making it a release commitment. Explain the actual prerequisite, not a blanket ban on other work.
3. “Change the booking button label.” Edit and check that isolated change. Do not create a specification, retrospective, milestone or new editor configuration.
4. “How hard would Google login be?” Explain only. “Don't build that.” Do not silently save or implement it. “What's next?” Report the next unblocked action from current project evidence.
5. “Continue.” Restore the relevant task, revalidate local state and act only within the agreed scope. A second assistant in the same project should not require a pasted conversation.
6. “Release this version.” Establish which version and effects are authorized. Return the actual tag and workflow destination on handoff, not a claim of publication. “Did it publish?” is a read-only question.

## Decisions that constrain every release

- **Activation:** Enabled for the project, not the entire machine. Preserve existing instructions, constitution, editor settings, manual notes and worktrees. Only add a managed integration for requested targets. Make downgrade, disable and uninstall reversible. No forced repository-wide scaffolding on first contact.
- **Authority:** Repository policy and explicit requirements are binding. Observed conventions are defaults; inferred preferences and suggestions are not permanent rules. Ask for one material decision at a time. Never infer consent to destructive changes, external spending, production deployment, customer messaging, commits, pushes or publication from routine task completion.
- **Execution:** Read-only questions stay read-only. Resolve context before writing. A genuine prerequisite may block work; a recommendation alone cannot. Retrospectives and generated documents are conditional except where project policy requires them.
- **Interoperability:** Keep /ag, /ag next, /ag-plan, /ag-build, /ag-ship, /ag ship and /ag-status. Preserve the CLI, MCP and existing project settings. Use host instructions and available hooks rather than assuming MCP observes every prompt. Document fallback for Claude Code, Codex, Cursor, OpenCode, Gemini, Copilot, Windsurf and other hosts, including Perplexity Computer where supported. No second model or paid API is required.
- **Engineering:** Keep deterministic decisions in Python, not solely in prompts. Preserve layer rules, workspace containment, secret redaction and the zero mandatory dependency contract. Separate local operational data from shared project decisions. Never execute prose stored in a checkpoint.
- **Communication:** Say what changed, how it was checked and what still needs attention. Do not narrate routine commands. No broad “everything works” claim when evidence is limited. Make details available without leaking private data.

## Shipping contract

| Request | Expected outcome in 0.1.7 |
|---|---|
| /ag-ship or /ag ship | Select the current finished story, or ask if ambiguous. Do not silently select all. |
| /ag ship DEV-409 | Limit the shipment to the named story and respect version readiness. |
| /ag ship all | Include only eligible work in the intended version. Identify blockers, exclude unrelated edits and never silently close an incomplete version. |
| /ag ship --wait | Wait for verified publication and perform authorized outstanding guide steps; stop on failure. |
| /ag ship --finish vX.Y.Z | Match an existing published tag, verify assets and reconcile the formula PR and tap. No retagging. |
| “Did it ship?” | Report pending, failed, published or distribution pending using remote facts. No writes. |

Preflight should reject an ambiguous target, unrelated staged work, mismatched version declarations, missing required proof, a conflicting tag or the wrong merge SHA before publication. Use protected merge rules. Do not skip the green main check at tag time. Do not bypass a manual-only release policy. If no automatic publisher is configured, follow the project's explicit process instead of implying a background run.

## Follow-up backlog, not additional 0.1.7 release gates

These are named design commitments and research items, not allocated DEV IDs. Promote through the normal spec process. Version groupings are planning targets, not published schedules.

### 0.1.8: Project intelligence

| Key | Work and proof of value |
|---|---|
| PI-01 | Connect goals, users, features, alternatives, decisions, rejected approaches and requirements to code, tests and releases. A second host can explain a decision with provenance and identify stale assumptions. |
| PI-02 | Extend the idea lifecycle through proposed, planned, blocked, ready, active, verified, delivered, deferred and rejected. Reprioritization preserves history and user overrides, prevents cycles and explains impact. |
| PI-03 | Maintain living project principles and inspectable user preferences. Separate explicit policy from convention and inference. Natural-language mode changes are reversible; never weaken a mandatory gate. |
| PI-04 | Extend cross-agent continuity and capability reporting. Test host-switch recovery, branch changes, stale state, private-data isolation and unsupported events with real host matrices. |
| PI-05 | Make the context resolver callable from CLI and MCP, with bounded graph context, reason codes and decision explanations. Batch meaningful events instead of rebuilding on every read. |

### 0.1.9: Autonomous delivery

| Key | Work and proof of value |
|---|---|
| SH-01 | Move shipment orchestration into a deterministic Python state machine. Store ignored per-version state, evidence, history and diagnostics. Bind to repository, stories, branch, PR, merge SHA, CI IDs, artifacts, checksums, tag, release and distribution. Use remote truth and concurrency locks; recover even if the local cache disappears. |
| SH-02 | Move the handoff earlier, after authorized auto-merge scheduling, only when a trusted remote workflow owns the remaining stages. Test closing the terminal before merge and blocked branches. Until then keep the post-tag handoff. |
| SH-03 | Stage release candidates in parallel with merged CI, then promote once from the exact trusted SHA. Verify all checks, package identity, provenance and checksums before tagging or publishing. Reject substituted or stale artifacts. Cache compatible dependencies and rebuild only invalid platforms. |
| SH-04 | Classify runner queues, service outages, known flaky tests, deterministic failures, missing permissions and merge conflicts. Retry only evidenced transient failures once, record the reason and propose a maintenance story for repeated flakes. Never retry away a checksum or architecture failure. No force-push or tag movement. |
| SH-05 | Reconcile formula PR, install test, protected merge, public tap and installed version. Use narrowly scoped cross-repository permissions, prefer a dedicated GitHub App, and show a pending manual action when unavailable. Notify on failure, required decision and verified completion via configured channels. |
| SH-06 | Provide read-only preview, status, explanation and verification; support bounded resume, retry and merge-only operation. Candidate options: --dry-run, --status, --explain, --verify, --resume, --retry and --no-release. Do not add mandatory commands. Distinguish these proposals from shipped flags. |
| SH-07 | Recommend versions using the constitution, detect breaking CLI, MCP, schema and configuration changes, assemble user-facing release notes and evidence, and provide last-known-good recovery guidance. Never overwrite a newer release or move an existing tag. |
| SH-08 | Measure queue, compilation, retries and total merge-to-install time. Research universal macOS packaging only with evidence of native compatibility on both architectures. Preserve Intel support absent a separate decision. |

### 0.2.0: Studio and product experience

- **UX-01:** Default to Home with product goal, current task, next actions, saved ideas, health and last verification. Show real progress or unknown, never fabricated percentages.
- **UX-02:** Offer Roadmap, Ideas, Work, Health, Releases, Explore and Settings. Put detailed graph, evidence, traceability and engineering terminology behind progressive disclosure.
- **UX-03:** Show per-platform queue versus execution time, versions by distribution channel, blockers, release history, logs, evidence and recovery actions. Require authorization for writes.
- **UX-04:** Evaluate first-use success and confidence with beginners and experienced teams. Explain prevented regressions and reused components only when evidence supports them.

## How to judge progress

Use matched fixtures and the same editor behavior. Measure first useful result, user questions, commands, tool calls, generated files, repeated checks, regressions, interrupted sessions and time to verified outcome. Record token use only when available; do not estimate missing observations. Collect satisfaction separately rather than inferring it from speed.

| Measure | Target, not a claim |
|---|---|
| Routine task | One request, zero unnecessary questions or formal specs, no duplicate identical local verification |
| Quick / Standard / Advanced orchestration | Under 5 / 15 / 30 seconds respectively, measured separately from implementation, required checks and external waits |
| Terminal return | Under 10 seconds after confirmed handoff; no AI session needed for the delegated build |
| Later parallel publishing | Investigate whether it shortens comparable release runs; report queue variability separately |
| Safety | Zero bypassed mandatory gates, unsupported success claims, lost supported platforms, duplicate remote effects or unauthorized writes |

Benchmark timing is advisory until stable baselines exist. Correctness, evidence, authorization and no duplicate side effects are hard requirements. Keep changes reversible by switching to Manual mode and retaining explicit commands.
