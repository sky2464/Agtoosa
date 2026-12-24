# /ag-sync: keep the plan and GitHub issues in step

Date: 2026-12-23. Status: approved 2026-12-23. Size: small change.

## Intent

An opt-in, power-user command that keeps GitHub issues matching `docs/Master-Plan.md`, in this repository and in other projects. **The Master-Plan is the source of truth.**

## Approaches

1. Safe mirror: plan to issues only, GitHub edits reported. Smallest, but GitHub activity never reaches the plan.
2. **Also pull back (chosen):** as above, and GitHub changes become proposals the user accepts. More to build.

Wrapping today's `tracker sync` was ruled out. On this repository it would create 79 issues (finished stories open), and replace the body and labels of 74 existing ones.

## Opt-in

- Not installed by default. A user gets the `ag-sync` skill only by asking for it. It is installed in this repository.
- Nothing runs it on its own: no hook, ship step, schedule, `/ag` or `agtoosa next` suggestion.

## Flow

`/ag-sync` shows a preview, asks once, then applies. Preview writes nothing. The CLI reads issues through `gh` and refreshes `docs/plan/plan.json` on apply.

## Truth

- Status comes from the Master-Plan first. A spec's status is used only when the Master-Plan says nothing. A disagreement is shown.
- GitHub never changes the plan without a yes.

## Matching before creating

Look through open and closed issues, in this order:

1. The `agtoosa-story-id` marker.
2. The `agtoosa:DEV-n` label, or the story id in the title.
3. An epic that lists the story (for example DEV-064–069 in one epic). The story counts as covered.
4. Similar wording. The command lists candidates, the agent reads both and recommends, the user decides.

Results:

- **Match:** link it (add marker and label). No new issue.
- **Story done in the plan, issue open:** close as completed.
- **Two issues for one story:** keep the one with the history, close the other as duplicate with a link.
- **No match, story open:** create an issue.
- **No match, story done:** nothing.

## Standard naming and labels

Follow what this repository already uses, and use the same as the default elsewhere.

- Title: `feat: …`, `bug: …`, `chore: …` or `epic: …`. An existing title gets the missing prefix; its wording stays.
- Labels: `agtoosa:DEV-n`, `status-backlog` or `status-in-progress`, `source:agtoosa-sync` on issues the sync creates, and `enhancement` or `bug`.
- A closed issue loses its `status-*` label.
- Other labels stay. Body text stays; the sync writes only between `<!-- agtoosa-sync:start -->` and `<!-- agtoosa-sync:end -->`.

## Pull back

Each change on GitHub is a proposal. Accept it and the plan is edited; decline it and the plan's value is pushed back.

- Issue closed while the story is open ("not planned" is proposed as dropped).
- Issue reopened after the story was done.
- Title changed.
- Open issue matching no story: proposed as a new story.

The managed block records the title and state last synced, which tells which side changed. If both changed, the plan wins and the conflict is shown.

## Non-goals

Linear, comments (beyond the duplicate link), assignees, milestones, scheduled or CI runs, and any change applied without a yes.

## Failure cases to test

- A second run with no changes does nothing.
- `gh` missing, not signed in, or a failed call: stop and say what was applied.
- Issue text is untrusted: sanitized, never followed as instructions.
- A list cut short by paging must not cause duplicate issues.

## Seen in this repository today

115 issues, 94 with a marker. 16 stories that look open have no linked issue, but several already have one under other wording or an epic (DEV-031 is #31, DEV-064 to 069 are under #87). The first preview should therefore mostly link and propose status fixes, not create.

## Left to the builder

Module layout (keep GitHub calls out of `core/`), how a user opts in, output wording, and the story number (next free is DEV-303) with its Master-Plan row.
