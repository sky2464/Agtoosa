---
name: ext-ml-pipeline
description: Machine learning workflow rules for data science teams
---

# ext-ml-pipeline

- Write the metric, the baseline and the pass threshold down before training.
- Version data, code and configuration together, so any run can be repeated.
- Split the data before fitting anything, and keep the test set untouched until the final check.
- Check for leakage: no feature may use information from after the prediction time.
- Record every run with its inputs, seed, metrics and output model, including the runs that failed.
- Release a model behind a gate: it beats the baseline, and the previous version can be restored.
- Watch input drift and live quality after release, with a named owner for the alert.

## When to use it

Use this pack when you build or change a machine learning pipeline: data preparation, training, evaluation or serving a model.

## Not for

- Choosing a training framework or an experiment tracker for you.
- Mobile clients that use the model: use `ext-react-native`.
- Cluster and GPU provisioning: use `infra`.

## Suggested story shape

1. `/ag-plan`: put the metric, baseline, threshold and data version in the acceptance criteria.
2. `/ag-build`: test the data checks and transforms first, then train.
3. Architecture and security review: check for leakage, personal data and the model's failure cases.
4. `/ag-ship`: record the evaluation run and the rollback step.
