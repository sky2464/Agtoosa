---
name: ext-ml-pipeline-examples
description: Worked example for the ext-ml-pipeline pack
---

# ML pipeline pack: examples

## Install it

```bash
agtoosa registry show ext-ml-pipeline            # what would be written
agtoosa registry install ext-ml-pipeline --yes   # writes .agtoosa/packs/ext-ml-pipeline/
```

Then point your assistant at the rules: "Read `.agtoosa/packs/ext-ml-pipeline/ext-ml-pipeline/SKILL.md` and follow it for this story."

## Example story: Predict which subscriptions will be cancelled

Acceptance criteria that follow the rules:

- Recall at 80% precision beats the current rule-based baseline on the held-out month.
- No feature uses data from after the prediction date.
- Training twice with the same seed, data and configuration gives the same metrics within 0.5%.
- The previous model can be restored with one documented step.

Tests to write first:

- Schema and range checks on the input table.
- Test that each feature timestamp is before its label timestamp.
- Evaluation run on the held-out month, saved with its configuration.

The example shows the shape of a good story. It is not proof that your change works; record your own test results.
