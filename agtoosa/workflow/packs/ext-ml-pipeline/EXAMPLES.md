---
name: ext-ml-pipeline
description: Examples for the ext-ml-pipeline pack
---

# Examples: ext-ml-pipeline

## Install

```bash
agtoosa registry show ext-ml-pipeline
agtoosa registry install ext-ml-pipeline --yes
```

The first command lists the files. The second writes them under `.agtoosa/packs/ext-ml-pipeline/ext-ml-pipeline/`.

## Example story

```bash
agtoosa spec new "Retrain the churn model with support-ticket features" --goal "Retrain the churn model with support-ticket features" --change feature
```

Criteria that can be checked:

- ROC AUC on the held-out month is at least 0.02 above the current model.
- No customer appears in both the training and the test split.
- Two runs with the same seed and data give the same metrics within 0.001.
