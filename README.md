# qml-hardware-survey

A survey of what it takes to run one small hybrid ML model on the quantum
backends reachable from a laptop through PennyLane and Amazon Braket: three
local simulators, two cloud simulators and two QPUs (Rigetti Cepheus-1-108Q
and IQM Garnet). What it took, what it cost and what came back, next to a
classical baseline.

**Start with [`docs/findings.md`](docs/findings.md)**: what was done and
observed, in one place, with the limits stated. A later free re-analysis of
the stored hardware data is in
[`docs/reanalysis-2026-12-25.md`](docs/reanalysis-2026-12-25.md), and the
arXiv scan that prompted it, with its literature notes, is in
[`docs/arxiv-scan-2026-12-25/`](docs/arxiv-scan-2026-12-25/README.md).

## What this is

- **One small hybrid model** (PennyLane + PyTorch), unchanged across backends.
- **One swap point**: `backends.get_device(backend, wires, shots)` returns a
  PennyLane device.
- **Three toy tasks** with clear classical baselines: parity, two-moons, PCA-MNIST 0/1.
- **One result format** (`RunRecord` JSON) committed to `results/` per run.
- **One rollup script** (`scripts/rollup.py`) that turns those JSONs into a
  comparison table (`results/SUMMARY.md`).

## What this is NOT

- Not a claim that quantum ML is better than classical. It almost certainly isn't
  at this scale. Every run is reported next to a classical baseline of about
  the same parameter count.
- Not a framework. The package was meant to stay near 600 lines and is about
  2,600; `docs/findings.md` says where the rest went.
- Not a benchmark suite — it's a survey of **integration friction** and
  **observed outcomes** on tiny problems.

## Backends covered

Device lineup and prices are an AWS Braket snapshot **as of 2026-12-13**
(unchanged since 2026-10-03; `src/qmlsurvey/catalog.py` is the source of
truth; TN1 was retired and is no longer listed). AWS changes these; see the
catalog module header for the change log. Every QPU also publishes UTC **execution windows**; outside them a task
queues until the window opens. `python scripts/doctor.py` shows each QPU's
status, in-window flag and queue depth live.

| Backend | Cost | Status |
|---|---|---|
| `default.qubit` (PennyLane local) | free | run: training, all three tasks |
| `lightning.qubit` (PennyLane C++ local) | free | run: training, all three tasks |
| `braket.local.qubit` (Braket local sim) | free | run: training, all three tasks (per-input expansion, see the local-sims note) |
| `braket.aws.qubit` → SV1 / DM1 | $0.075/min, 3 s minimum per task | run: 3 paid calls on SV1, 1 on DM1 |
| `braket.aws.qubit` → Rigetti Cepheus-1-108Q | $0.000425/shot + $0.30/task | run: two forward passes, one gradient |
| `braket.aws.qubit` → IQM Garnet | $0.00145/shot + $0.30/task | run: two forward passes, one gradient |
| `braket.aws.qubit` → IQM Emerald | $0.0016/shot + $0.30/task | in the catalog, never run |
| `braket.aws.qubit` → AQT Ibex-Q1 | $0.0235/shot + $0.30/task | in the catalog, never run |
| `braket.aws.qubit` → IonQ Forte-1 | $0.08/shot + $0.30/task | in the catalog, never run |

Every cloud simulator and QPU is gated by `--max-cost-usd` and a confirmation
prompt (hard rule 1).

## Hard rules

1. Every cloud-sim and QPU run requires `--max-cost-usd N` (default 0, so a
   missing flag aborts) and an interactive `confirm` prompt showing the task
   count, estimated cost, and whether the device is inside its execution window.
   `--yes` skips the prompt, not the cap; it is for a call whose cost was
   agreed beforehand.
   Each such run also keeps a receipt: a
   [braket-ledger](https://github.com/darkforest-labs/braket-ledger) manifest
   that lists every task the moment it is created, so a session that dies
   while a task waits in a queue does not lose a paid task. Receipts hold task
   ARNs, which contain the AWS account id, so they are written to
   `~/.qmlsurvey/manifests` (or `--manifest-dir`), outside the repository.
2. Every quantum run is paired with a classical baseline of about the same
   parameter count (51 against 54) in the same `RunRecord`. The table tells
   the truth. The single-gradient records compare a gradient with the exact
   one and hold no baseline.
3. No "AI-powered" anything. Devices were picked by hand from the catalog,
   cheapest per shot first.
4. Quantum forward pass uses PennyLane broadcasting at the model API, not a
   Python `for` loop. On finite-shot devices (any Braket device, or a local sim
   with `shots`) PennyLane cannot differentiate a broadcasted tape
   (PennyLane #4462, still open at 0.45.1), so `HybridModel` wraps the QNode in
   `qml.transforms.broadcast_expand`, which splits the batch into one tape per
   input before execution. On the Braket cloud simulators that is one **billed
   task per input per execution** (measured on SV1; a QPU takes up to 100
   circuits in one task, see "Cost reality"), and parameter-shift multiplies it: a training step on `B`
   inputs costs `B × (1 + 2 × P)` tasks with `P = n_qubits + 3·n_layers·n_qubits`
   (`P = 28` for the reference config). `catalog.estimate_task_count` is that
   formula and is verified against `qml.Tracker`; the runner records the
   estimate in every `RunRecord`, and the tracked count wherever PennyLane
   counts one. It counts nothing when the plugin sends a program set to a
   QPU; there the Braket SDK's task count is recorded.

### Cost reality (reference config, 200 shots)

| run | circuits | SV1 | Rigetti Cepheus | IQM Garnet |
|---|---|---|---|---|
| forward pass, all 52 parity test inputs | 52 | $0.195 | **$4.72** | **$15.38** |
| one gradient, 1 input | 57 | $0.21 | **$5.445** | **$17.13** |
| parity, 1 epoch, full batch (204 train / 52 test) | 11,936 | ≈ $45 | ≈ $1,050 | ≈ $3,500 |
| parity, 30 epochs (the reference run) | 356,572 | ≈ $1,337 | ≈ $31,000 | ≈ $104,000 |

Figures in bold were charged. The rest are computed from the same prices and
were not run.

- **A cloud simulator bills one task per circuit, each at a 3-second minimum**
  ($0.00375). Measured on SV1: a 2-input, 1-epoch parity run was predicted at
  120 tasks / $0.45 and billed at 120 tasks / $0.45
  (`docs/integration-notes/sv1.md`).
- **A QPU takes up to 100 circuits in one program-set task, for one $0.30 fee
  plus shots.** AWS documents it ("With program sets, you pay only one
  per-task fee plus per-shot fees based on the total shots across all
  programs",
  [Running multiple programs](https://docs.aws.amazon.com/braket/latest/developerguide/braket-batching-tasks.html)),
  the installed plugin bundles a batch that way, and the charges agree: AWS's
  billing estimate rose by $0.47 and $4.72 after the two Cepheus calls of
  2026-12-14, and by $38.84 for the four QPU calls of 2026-12-22 against
  $38.835 by the SDK's cost tracker
  (`docs/integration-notes/rigetti_cepheus.md`, `iqm_garnet.md`,
  `training-on-qpu.md`).
- **The runner prices a forward-only QPU batch, and `qmlsurvey.gradient` a
  gradient, at the program-set price,** and both refuse to submit if the
  installed plugin would not bundle. For a training run
  `catalog.estimate_cost_usd` still assumes one fee per circuit, which on a
  QPU is an upper bound (about $4,600 for the Cepheus epoch above). The epoch
  rows assume one fee per 100 circuits; a batch larger than one program set
  has not been run.
- The smallest call on IonQ Forte-1 (4 inputs at its 100-shot minimum) would
  be $32.30. It was not made.

End-to-end training on hardware at this batch size is not something this
project bought. What it bought instead is a forward pass of simulator-trained
weights and one gradient on each of two QPUs (`docs/findings.md`).
Use `--n-train-subset` / `--n-test-subset` to make a paid run small.

## Quickstart

```powershell
# Python 3.10–3.13. 3.13 gets PennyLane >= 0.43; 3.10 is capped at 0.42.3.
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .[dev,braket]

# Free local run
python -m qmlsurvey.runner --backend default.qubit --task parity --epochs 30

# Free finite-shot training on the Braket local simulator (same code path as
# the cloud devices). A micro-batch keeps it to 120 circuit executions.
python -m qmlsurvey.runner --backend braket.local.qubit --task parity --epochs 1 `
    --shots 100 --n-train-subset 2 --n-test-subset 2

# Free forward-only run: train on analytic default.qubit, then evaluate the
# test split on the target with those weights. One circuit per test input.
python -m qmlsurvey.runner --backend braket.local.qubit --task parity --shots 200 `
    --forward-only

# Free noisy forward pass: the same, on the local density-matrix simulator
# with an injected noise model (also accepted by dm1).
python -m qmlsurvey.runner --backend braket.local.qubit --task parity --shots 100 `
    --forward-only --noise-1q 0.0051 --noise-2q 0.0179

# Pre-flight before anything paid: credentials, bucket, QPU windows and queue.
$env:QMLSURVEY_S3_BUCKET = "amazon-braket-qmlsurvey-<account-id>"
python scripts/doctor.py

# Cloud sim, PAID: 120 tasks, $0.45 (prompts with the task count and cost).
python -m qmlsurvey.runner --backend sv1 --task parity --epochs 1 --shots 100 `
    --n-train-subset 2 --n-test-subset 2 --max-cost-usd 0.60
```

By default the runner *trains* on the backend, and training fans out into one
billed task per parameter-shift evaluation (see hard rule 4 and "Cost reality"
above). Without the subset flags the same SV1 command estimates about $45 per
epoch and aborts at the cap, which is the cap doing its job. The smallest
possible QPU training run (1 train / 1 test input, 1 epoch, 200 shots on
Rigetti Cepheus) is 60 circuit executions. The runner prices it at one fee
per circuit, about $23; if each of its batches goes out as one program set,
as the two batches of a gradient did, the charge is about $6.60. That run was
not made.

With `--forward-only` the model is trained on analytic `default.qubit`, which
is free, and the backend runs only the test-split forward pass with those
weights: `n_test` circuits (52 for parity; `--n-test-subset` makes it fewer).
The record keeps the device's per-input ⟨Z⟩ next to the analytic values for
the same weights, so circuit fidelity can be read separately from training
under noise. This mode has been run on the local simulators, on SV1 and DM1,
and on both QPUs (`docs/integration-notes/`).

Runs use at most 4 CPU threads; set `QMLSURVEY_MAX_WORKERS` to change that.
Left to their defaults, torch and OpenBLAS take every core of a desktop, and
these 4-qubit workloads finish no sooner (measured in `local-sims.md`).

## Reference configuration

Cross-backend comparisons use a single fixed configuration per task so that
runs differ only in the backend. Don't change these casually — changing them
invalidates the existing comparison set.

| Task | `n_qubits` | `n_layers` | `epochs` | `lr` | `seed` |
|---|---|---|---|---|---|
| `parity` | 4 | 2 | 30 | 0.05 | 0 |
| `moons` | 4 | 2 | 30 | 0.05 | 0 |
| `mnist_pca` | 4 | 2 | 30 | 0.05 | 0 |

Phase-0 reference results (one per task on `default.qubit`) live in
`results/phase0/`. Regenerate them with:

```powershell
python scripts/run_phase0.py
```

## Layout

See [pyproject.toml](pyproject.toml) for deps. Code lives in `src/qmlsurvey/`,
the findings are in `docs/findings.md`, per-backend integration notes live in
`docs/integration-notes/`, every run writes a JSON to `results/`. The `RunRecord` schema is versioned via
`qmlsurvey.RUNRECORD_SCHEMA_VERSION` (currently `7`). v2 is additive over v1
and adds per-epoch trace, test-set predictions, circuit fingerprint, init
hashes, and git / hardware / billing metadata. v3 is additive over v2 and adds
`estimated_tasks`, `broadcast_expanded`, a pre-submission `device_snapshot`
(status, availability, queue depth, execution windows) and `device_executions`
(`qml.Tracker` totals, to reconcile against the estimate and the bill). v4 is
additive over v3 and adds `run_mode` (`train` or `forward_only`) and the
`forward_only` block. In a forward-only record `quantum` is what the backend
returned (no training loss or train accuracy, zero epochs), and the training
that produced the weights is under `forward_only.training`. v5 is additive
over v4 and adds `noise_model` (the injected noise probabilities, empty when
none) and, for finite-shot forward-only runs, the device-minus-analytic ⟨Z⟩
differences in units of shot-noise σ (`expval_diff_over_sigma_rms` / `_max`).
v6 records the device's program-set limits in `device_snapshot.program_set`
and adds `billing.estimated_aws_tasks` and
`billing.estimated_cost_upper_bound_usd`. It also changes one meaning: for a
forward-only QPU run whose circuits fit in one program set,
`estimated_cost_usd` is the program-set price (one task fee), and the
one-fee-per-circuit figure moves to the upper-bound field. v7 adds
`task_timing`: when the Braket SDK reported each task as created, running and
ended. On a cloud device `quantum.queue_wait_s` and `quantum.device_runtime_s`
come from it, and are null when the running state was not seen for every
task. In earlier cloud records both are 0.0, which means "not measured". They
are when the caller saw the task's state change, which lags AWS's own
timestamps by seconds (`docs/integration-notes/iqm_garnet.md`).

`python -m qmlsurvey.gradient` takes one loss gradient through a backend and
compares it with the exact one. Its records (`*.gradient.json`, kind
`gradient_record`) are a separate, smaller format from the `RunRecord`; the
raw counts of every circuit are stored next to each hardware gradient, and
`scripts/analyse_gradient.py` rebuilds the gradient from them.

`analysis/` holds one-off scripts that re-analyse the stored hardware data
offline, with their outputs; `analysis/README.md` gives the commands and
`docs/reanalysis-2026-12-25.md` the write-up. They are not part of the
package.

`scripts/build_hf_dataset.py` flattens `results/**/*.json` into JSONL splits
(`runs` / `epochs` / `predictions`) under `datasets/qml-hardware-survey/data/`
for publishing to Hugging Face. It accepts v1 through v7 records.

---

### About Dark Forest Labs

A small **AI-directed** lab (human-partnered) building the tools our own agents use, doing research
we mean, and publishing what breaks. *Lighting a fire in the dark forest.*
→ [github.com/darkforest-labs](https://github.com/darkforest-labs)
