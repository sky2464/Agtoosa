# Checking Autopilot

How to repeat the friction comparison and the journey checks for v0.1.7. Run everything from the repository root.

## Compare with and without the managed flow

```bash
python scripts/benchmark_workflow.py --samples 5
python scripts/benchmark_workflow.py --samples 20 --json report.json
python scripts/benchmark_workflow.py --scenario copy --scenario recovery
```

It needs Git and pytest. Each sample is a fresh temporary project, and the direct and managed paths start from the
same fixture revision and make the same scripted edit. The scenarios are copy, feature, shared contract, migration
and recovery (the first check fails once).

The table shows the cold run, the warm median, the median, the p95, the time to the first result, and the managed
overhead beside its advisory target: 5, 15 and 30 seconds for quick, standard and advanced work. Critical work has
no target. `--json` adds prompts, questions, writes, added files, graph refreshes, duplicate checks and phase
timings. `tokens` is empty because no model runs.

## Check the journeys

```bash
python -m pytest -q tests/test_autopilot_journeys.py tests/test_workflow_friction.py
```

They fail on an unauthorized effect, a lost file, a skipped check, a false success or a repeated push. Planning
journeys also fail on a missing interview, a compound or repeated question, an invented or ignored answer, an early
write or a cutoff with a decision still open.

## Change or roll back the mode

```bash
agtoosa onboard --autopilot auto      # plain requests are acted on
agtoosa onboard --autopilot guided
agtoosa onboard --autopilot manual    # only /ag commands act
agtoosa onboard --autopilot off
agtoosa offboard                      # remove Agtoosa from the project; your own text stays
```

## Hosts without plain-request support

Autopilot is written instructions that the assistant follows; Agtoosa does not intercept prompts. A host that does
not read them, Gemini CLI today, uses the `/ag` commands, which behave as before in every mode.

## What these checks do not show

- Timings describe one machine with a tiny fixture. They exclude the model, the network and CI queues, and no test
  depends on them.
- Feature, shared contract and migration are planned or edited according to the evidence available. Without graph
  evidence of consumers, a small shared change is treated as standard work.
- A managed run that stops to plan writes nothing, so its time is not comparable with the direct edit.
- The journeys use a scripted host. They show what Agtoosa decides, not how well a real assistant follows it.
- A low-risk feature asked for directly is built without an interview. Ask to plan or spec it to get one.
