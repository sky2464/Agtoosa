# Metrics kit

Measure how well the workflow works for you, from records you already have. This page collects nothing, and Agtoosa sends no usage data anywhere. Every measure is optional and none of them is a gate.

## Rules before you publish a number

1. **Choose to measure.** The person who owns the records decides, before any value is written down.
2. **Say what was counted.** A percentage without a population, a time window and a rule for missing values means nothing.
3. **Leave gaps as gaps.** Never guess a missing date or result. Mark the measure "undefined" instead.
4. **Remove private details.** No names, email addresses, tokens, private links or code. Prefer totals.
5. **Do not score people.** Counts of findings or finished stories say nothing about one person's work.
6. **Do not claim a cause.** "Cycle time fell after we started" is a fact. "Agtoosa made us faster" needs an experiment.
7. **Label made-up examples** as made up.

## Record

Copy this for each measure:

```markdown
### <name of the measure>

- Question it answers:
- Population:
- Formula:
- Time window, with time zone:
- Source files or commands:
- Left out, and why:
- Missing values:
- Result:
- Limits (sample size, bias):
- May be published: yes / no, decided by <owner> on <date>
```

## Six measures

| Measure | Formula | Where the numbers are | Do not count |
|---|---|---|---|
| Install success | installs that pass `agtoosa doctor` / installs started | your own notes | downloads |
| Gate use | changes with an `agtoosa review` run / changes merged | CI history | the gate file merely existing |
| Handoff success | sessions that continued without asking again / handoffs written | `docs/handoffs/` and your notes | the text of the handoff |
| Second-model findings | findings confirmed / findings reported | `.agtoosa/evidence/cross-review.jsonl` | findings per person |
| Cycle time | median of (shipped - approved) | `agtoosa status git`, the changelog | stories with no start or end date |
| Upkeep | open maintenance items and days since the last review, on one date | your issue tracker | it is a snapshot, not a promise to respond |

Agtoosa also keeps local measurements of finished tasks. `agtoosa status metrics` shows them, and `agtoosa economics` estimates the token cost of one transcript file. Both read local files only.

When the numbers are ready for others to read, use the [case study template](case-study-template.md).
