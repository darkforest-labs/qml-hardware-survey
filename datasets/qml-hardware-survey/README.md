---
license: cc-by-4.0
pretty_name: QML Hardware Survey
tags:
  - quantum-machine-learning
  - hybrid-models
  - pennylane
  - braket
task_categories:
  - tabular-classification
  - other
size_categories:
  - n<1K
configs:
  - config_name: runs
    data_files: data/runs.jsonl
  - config_name: epochs
    data_files: data/epochs.jsonl
  - config_name: predictions
    data_files: data/predictions.jsonl
---

# QML Hardware Survey

A capability-probe dataset: one small hybrid quantum-classical model next to a
classical MLP of about the same parameter count, across three local simulators, two cloud
simulators and two cloud QPUs (Rigetti Cepheus-1-108Q and IQM Garnet). Each
row of `runs` is one run recorded by the
[`qml-hardware-survey`](https://github.com/darkforest-labs/qml-hardware-survey)
project: 19 runs at its `v0.1.0`. On the QPUs and cloud simulators a run is a
forward pass of weights trained on a simulator, except one two-input training
run on SV1. The project's findings are in `docs/findings.md` there.

This is a **hoarder-style** dataset: every run keeps full hyperparameters,
per-epoch loss/accuracy/grad-norm trace, test-set predictions, circuit
gate-counts, init-weight hashes, git SHA, and (where applicable) cloud
billing metadata. The intent is to enable secondary analysis (loss
landscapes, barren plateau scans, classical vs. quantum scaling) without
requiring a re-run.

## Splits / configs

* **runs** — one row per run. Flat hyperparameters + final metrics
  + circuit fingerprint + billing.
* **epochs** — long format. One row per (`run_id`, `model_kind`, `epoch`)
  with `loss`, `train_acc`, `test_acc`, `grad_l2`, `param_l2`, `wall_s`.
* **predictions** — long format. One row per (`run_id`, `model_kind`,
  `sample_idx`) with `y_true`, `y_pred`, `logits`.

Join everything on `run_id` (plus `model_kind` for the long splits).

## Schema versioning

The upstream `RunRecord` schema is pinned via
`qmlsurvey.RUNRECORD_SCHEMA_VERSION`. The stored records are at v2 to v7:
the simulator runs of Phases 0 and 1 at v2 and v5, the paid runs at v3 to
v7. The builder also accepts v1; such a record would contribute a row to
`runs` and none to `epochs` / `predictions`, whose fields did not exist yet.

v3 is additive and fills these `runs` columns (null on older records):
`n_train`, `n_test`, `estimated_tasks`, `executed_tasks`,
`broadcast_expanded`, `billing_billed_tasks`, `billing_billed_duration_ms`,
`billing_billed_cost_usd`, `device_status_at_submit`,
`device_available_at_submit`. `estimated_tasks` vs `executed_tasks` and
`estimated_cost_usd` vs `billing_billed_cost_usd` are the pairs to compare
for any paid Braket run.

v4 is additive and adds `run_mode` (`train` or `forward_only`),
`forward_trained_on`, `forward_expval_abs_diff_max`,
`forward_expval_abs_diff_mean`, `forward_prediction_agreement`,
`forward_reference_test_acc` and `hardware_max_workers` to `runs`. In a
`forward_only` run the model was trained on an analytic simulator and the
backend only evaluated the test split: the `quantum_*` columns are what the
backend returned, `quantum_final_train_acc` and `quantum_final_loss` are null,
and `epochs` and `predictions` carry a third `model_kind`,
`quantum_reference`: the training trace on the analytic simulator and that
simulator's predictions for the same weights.

v5 is additive and adds `noise_model_json` (the gate-depolarizing probabilities
injected into a density-matrix simulator; null when the device ran as it is) and
`forward_expval_diff_over_sigma_rms` / `_max`: the device-minus-analytic ⟨Z⟩
differences of a finite-shot forward-only run, in units of each value's
shot-noise σ. An RMS near 1 is sampling error alone.

v6 adds `billing_estimated_aws_tasks`, `estimated_cost_upper_bound_usd` and
`program_set_max_executables`, and changes one meaning. A forward-only QPU run
whose circuits fit in one Braket program set is sent as a single task, so from
v6 its `estimated_cost_usd` is the program-set price (one task fee plus
shots) and the one-fee-per-circuit figure is the upper-bound column. In
earlier records `estimated_cost_usd` is always one fee per circuit.
`estimated_tasks` remains the number of circuits in every version.

v7 adds `task_timing_n_tasks`, `task_timing_n_running_observed`,
`task_timing_span_s` and `task_timing_max_poll_gap_s`, and changes one meaning.
The runner now records when the Braket SDK reported each task as created,
RUNNING and ended. From v7, on a cloud device, `quantum_queue_wait_s` is the
time the tasks spent before the RUNNING state and `quantum_device_runtime_s`
the time they spent in it, summed over tasks; both are null when RUNNING was
not observed for every task. In earlier cloud records the two columns are 0.0
and mean "not measured". `task_timing_span_s` is the time from the first task
being created to the last one ending, and `task_timing_max_poll_gap_s` is the
largest gap between two reads of the task's state.
The wait and running figures are when the caller saw the task's state change; that
state lags AWS's own timestamps by seconds, so for a short task use the span.

## What this dataset is not

* Not an accuracy benchmark. The hybrid model is tiny (4 qubits, 2 layers in
  every run) and the toy tasks (parity, two-moons, MNIST 0-vs-1 reduced to 4
  features) are picked for diagnosability, not for headline numbers. The
  parity data has 16 distinct inputs, so its train and test splits share
  inputs.
* Not a barren-plateau dataset. The per-epoch `grad_l2` trace is here; the
  trainability sweep over circuit sizes is in the repository
  (`results/phase1/trainability/`), not in these splits.
* Not a hardware leaderboard. The QPU runs are single-seed forward passes of
  simulator-trained weights, one or two per device, not statistically powered
  comparisons.
* Not everything the project recorded. The two single-gradient records and
  the raw task data of the hardware runs (counts, compiled circuits,
  calibration) are in the repository, under `results/phase4/` and next to
  each hardware record.

## License

Released under CC-BY-4.0. Cite as:

```
@misc{qml-hardware-survey,
  author = {Sheppard, Brian},
  title  = {QML Hardware Survey},
  year   = {2026},
  url    = {https://github.com/darkforest-labs/qml-hardware-survey}
}
```
