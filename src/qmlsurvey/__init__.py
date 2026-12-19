"""qml-hardware-survey: small hybrid model, many backends, honest comparisons."""

import os

__version__ = "0.1.0"

# CPU threads one run may use. Left alone, torch, OpenMP and OpenBLAS size
# their thread pools to the machine (14 and 20 threads on a 14-core / 20-thread
# desktop). Measured there on 2026-12-13: the reference workloads then average
# 2.5 to 14 busy cores and finish no sooner than with 2 threads, where they
# average 1.1 to 2.0. See docs/integration-notes/local-sims.md.
DEFAULT_MAX_WORKERS = 4


def max_workers() -> int:
    """Thread cap for this process: `QMLSURVEY_MAX_WORKERS`, default 4, never
    more than the machine has. Applied to torch (`model.py`) and, through the
    environment variables below, to OpenMP and BLAS."""
    try:
        n = int(os.environ.get("QMLSURVEY_MAX_WORKERS", DEFAULT_MAX_WORKERS))
    except ValueError:
        n = DEFAULT_MAX_WORKERS
    return max(1, min(n, os.cpu_count() or 1))


# BLAS and OpenMP pools read these when their library first loads, so set them
# as early as this package is imported. A value already in the environment wins.
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_var, str(max_workers()))

# Bump when RunRecord fields change in a non-additive way.
# v1 -> v2: additive only. New optional blocks (default empty/None):
#   epoch_trace (per-epoch loss/acc/grad_l2/param_l2 inside TrainStats),
#   git, circuit_fingerprint, init_params_sha256, predictions,
#   hardware, billing. Old v1 readers should ignore unknown keys.
# v2 -> v3: additive only. New optional blocks (default empty):
#   device_snapshot (status / availability / queue depth / execution windows
#   captured before submission), device_executions (qml.Tracker totals for the
#   quantum model vs. the pre-run task estimate), estimated_tasks, and
#   broadcast_expanded (whether the batch was split per input, see model.py).
# v3 -> v4: additive only. run_mode ("train" or "forward_only") and the
#   forward_only block (reference training stats, device vs analytic <Z> per
#   input). In a forward_only record `quantum` describes what `backend`
#   returned: final_train_acc and final_loss are null, epochs is 0.
#   hardware gains max_workers and torch_threads.
# v4 -> v5: additive only. noise_model (the injected noise probabilities, {}
#   when none) and, in the forward_only block, expval_diff_over_sigma_rms /
#   _max: device-minus-analytic <Z> in units of each value's shot-noise sigma.
# v5 -> v6: additive, with one change of meaning. device_snapshot gains
#   program_set ({max_executables, max_total_shots}) where the device
#   advertises program sets, and billing gains estimated_aws_tasks and
#   estimated_cost_upper_bound_usd. For a forward-only QPU run whose circuits
#   fit in one program set, estimated_cost_usd is now the program-set price
#   (one task fee) instead of one fee per circuit; the per-circuit figure is
#   kept as billing.estimated_cost_upper_bound_usd. estimated_tasks is still
#   the number of circuits.
# v6 -> v7: additive, with one change of meaning. task_timing holds when the
#   Braket SDK reported each task as created, RUNNING and ended (timing.py).
#   On a cloud device quantum.queue_wait_s and quantum.device_runtime_s are
#   now taken from it, and are null when the RUNNING state was not observed
#   for every task. In earlier cloud records both are 0.0 and mean "not
#   measured".
RUNRECORD_SCHEMA_VERSION = 7
