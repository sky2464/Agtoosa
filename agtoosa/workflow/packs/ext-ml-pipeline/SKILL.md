---
name: ext-ml-pipeline
description: Machine learning pipelines: data, experiments and model release
---

# ext-ml-pipeline

- Version the data, code and configuration of every training run together.
- Split the data before any fitting, and keep the test set out of tuning.
- Compare each model with a simple baseline on the same split.
- Give every released model a rollback version and a monitored quality metric.

## When to use it

Use this pack when a story changes data preparation, training, evaluation or model serving.

- Write the metric, the data split and the smallest accepted gain into the criteria before training.
- Save the run configuration, seed and metrics as evidence.
- Test data checks and feature code like any other code.

## What it does not cover

- General API work around a model: see `api`.
- GPU or cluster provisioning: see `infra`.
- Experiment tracking software: the pack installs none.

## Suggested story shape

1. `/ag-plan`: state the baseline, the metric, the split and the gain that counts as success.
2. `/ag-build`: test the data checks first, then train, and save the metrics and configuration as evidence.
3. `/ag-ship`: release only when every criterion has a passing test or saved evidence.
