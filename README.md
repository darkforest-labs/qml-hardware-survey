# qml-hardware-survey

A systematic survey of what it takes to interface a small ML model with each
real quantum computing backend reachable from a laptop. Outcomes and integration
techniques, side-by-side with classical baselines.

## What this is

- **One small hybrid model** (PennyLane + PyTorch), unchanged across backends.
- **One swap point**: `backends.get(name)` returns a PennyLane device.
- **Three toy tasks** with clear classical baselines: parity, two-moons, PCA-MNIST 0/1.
- **One result format** (`RunRecord` JSON) committed to `results/` per run.
- **One rollup script** (`scripts/rollup.py`) that turns those JSONs into a
  comparison table (`results/SUMMARY.md`).

## What this is NOT

- Not a claim that quantum ML is better than classical. It almost certainly isn't
  at this scale. Every quantum result is reported next to a parameter-matched
  classical baseline.
- Not a framework. ~600 LOC total target.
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
| `default.qubit` (PennyLane local) | free | working |
| `lightning.qubit` (PennyLane C++ local) | free | working |
| `braket.local.qubit` (Braket local sim) | free | working (training via per-input expansion — see local-sims note) |
| `braket.aws.qubit` → SV1 / DM1 | ~$0.075/min | gated by `--max-cost-usd` |
| `braket.aws.qubit` → Rigetti Cepheus-1-108Q | ~$0.000425/shot + $0.30/task | gated, manual confirm |
| `braket.aws.qubit` → IQM Garnet | ~$0.00145/shot + $0.30/task | gated, manual confirm |
| `braket.aws.qubit` → IQM Emerald | ~$0.0016/shot + $0.30/task | gated, manual confirm |
| `braket.aws.qubit` → AQT Ibex-Q1 | ~$0.0235/shot + $0.30/task | gated, manual confirm |
| `braket.aws.qubit` → IonQ Forte-1 | ~$0.08/shot + $0.30/task | gated, manual confirm |

## Hard rules

1. Every cloud-sim and QPU run requires `--max-cost-usd N` (default 0, so a
   missing flag aborts) and an interactive `confirm` prompt showing the task
   count, estimated cost, and whether the device is inside its execution window.
   Each such run also keeps a receipt: a
   [braket-ledger](https://github.com/darkforest-labs/braket-ledger) manifest
   that lists every task the moment it is created, so a session that dies
   while a task waits in a queue does not lose a paid task. Receipts hold task
   ARNs, which contain the AWS account id, so they are written to
   `~/.qmlsurvey/manifests` (or `--manifest-dir`), outside the repository.
2. Every quantum run is paired with a same-parameter-count classical baseline in
   the same `RunRecord`. The table tells the truth.
3. No "AI-powered" anything. Device picking is a 40-line weighted rubric.
4. Quantum forward pass uses PennyLane broadcasting at the model API, not a
   Python `for` loop. On finite-shot devices (any Braket device, or a local sim
   with `shots`) PennyLane cannot differentiate a broadcasted tape
   (PennyLane #4462, still open at 0.45.1), so `HybridModel` wraps the QNode in
   `qml.transforms.broadcast_expand`, which splits the batch into one tape per
   input before execution. On the Braket cloud simulators that is one **billed
   task per input per execution** (measured on SV1; QPUs may bundle, see the
   caveat under "Cost reality"), and parameter-shift multiplies it: a training step on `B`
   inputs costs `B × (1 + 2 × P)` tasks with `P = n_qubits + 3·n_layers·n_qubits`
   (`P = 28` for the reference config). `catalog.estimate_task_count` is that
   formula and is verified against `qml.Tracker`; the runner records both the
   estimate and the tracked count in every `RunRecord`.

### Cost reality (reference config, 200 shots)

| run | circuit executions | SV1 (billed model) | Rigetti Cepheus (upper bound) | IonQ Forte-1 (upper bound) |
|---|---|---|---|---|
| parity, 1 epoch, full batch (204 train / 52 test) | 11,936 | ≈ $45 | ≈ $4,600 | ≈ $194,000 |
| parity, 30 epochs (roadmap reference) | 356,572 | ≈ $1,337 | ≈ $137,000 | — |
| one gradient step, 1 input | 60 | $0.23 | ≈ $23 | ≈ $978 |

> **Caveat (2026-10-05): the QPU columns are an unverified upper bound.**
> They assume one $0.30 task fee per circuit execution, which is what SV1
> does and what was billed there. Braket *program sets* pack up to 100
> circuits into one task with a single task fee. On 2026-10-04 the live device
> properties showed every in-catalog QPU advertising the program-set action
> (100 executables per task) while SV1 and DM1 do not, and the installed
> `amazon-braket-pennylane-plugin` 1.35.2 bundles batches into program sets
> automatically when the device supports them. If that holds at billing time,
> the QPU cost is roughly `executions × shots × per-shot price` plus one task
> fee per 100 circuits: about **$5.50** for one gradient step on one input on
> Cepheus (not $23), about **$1,050** for one full-batch epoch (not $4,600),
> and about **$4.70** for a forward pass over all 52 parity test inputs. IonQ
> barely changes because its per-shot price dominates either way.
>
> **Update 2026-12-14.** The first QPU call (Cepheus, 4 circuits × 100 shots)
> went out as **one** program-set task of 4 executables, and the AWS developer
> guide states the price: "With program sets, you pay only one per-task fee
> plus per-shot fees based on the total shots across all programs"
> ([Running multiple programs](https://docs.aws.amazon.com/braket/latest/developerguide/braket-batching-tasks.html)).
> That makes the call $0.47, which is also what the SDK's cost tracker
> reports. A second call the same day,
> all 52 parity test inputs at 200 shots, also went out as one task ($4.72).
> AWS's billing estimate for the account, read 2026-12-19, rose by exactly
> $0.47 and $4.72 after the two calls
> (`docs/integration-notes/rigetti_cepheus.md`, Spend).
> The runner now prices a
> forward-only QPU batch that fits in one program set as one task and checks,
> before submitting, that the installed plugin will bundle it.
> `catalog.estimate_cost_usd` keeps the one-fee-per-circuit upper bound for
> everything else, training included, so the training figures in the table
> above are still upper bounds. See `docs/integration-notes/rigetti_cepheus.md`.
>
> **Update 2026-12-22.** The same two calls on IQM Garnet also went out as
> one program-set task each, at $0.88 and $15.38 by the SDK's cost tracker,
> the runner's estimates to the cent. All 52 test predictions matched the
> exact model, and the expectation values kept 0.83 of their ideal size
> against 0.57 on Cepheus. See `docs/integration-notes/iqm_garnet.md`.
>
> **Update 2026-12-22, Phase 4.** One parameter-shift gradient (57 circuits,
> two program-set tasks) was taken on each device: $5.45 on Cepheus and
> $17.13 on Garnet, as estimated. Over all 54 trainable parameters its cosine
> with the exact gradient is 0.955 on Cepheus and 0.991 on Garnet; shot noise
> alone, on a simulator, gives 0.991. See
> `docs/integration-notes/training-on-qpu.md`.
>
> AWS's billing estimate, read 2026-12-23, rose by $38.84 for the four paid
> calls of 2026-12-22, against $38.835 by the SDK tracker.

End-to-end training on hardware at this batch size is not something this
project will buy under either cost model; see `ROADMAP.md` Phase 4 for the
re-scoped question. On the cloud simulators the task model is not theoretical: a
2-input, 1-epoch parity run on SV1 (2026-10-04) was predicted at 120 tasks /
$0.45 and billed at 120 tasks / $0.45 (`docs/integration-notes/sv1.md`).
Use `--n-train-subset` / `--n-test-subset` to make a paid run that small.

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
Rigetti Cepheus) is 60 circuit executions: at most about $23, and possibly
about $6.60 if program sets bundle them (unverified, see the caveat under
"Cost reality").

With `--forward-only` the model is trained on analytic `default.qubit`, which
is free, and the backend runs only the test-split forward pass with those
weights: `n_test` circuits (52 for parity; `--n-test-subset` makes it fewer).
The record keeps the device's per-input ⟨Z⟩ next to the analytic values for
the same weights, so circuit fidelity can be read separately from training
under noise. This mode has been run on the local simulators and once on SV1
(2026-12-13: 4 inputs, $0.015 predicted and billed; `sv1.md`). It has not been
run on a QPU.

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
per-backend integration notes live in `docs/integration-notes/`, every run
writes a JSON to `results/`. The `RunRecord` schema is versioned via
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

`scripts/build_hf_dataset.py` flattens `results/**/*.json` into JSONL splits
(`runs` / `epochs` / `predictions`) under `datasets/qml-hardware-survey/data/`
for publishing to Hugging Face. It accepts v1 through v7 records.

---

### About Dark Forest Labs

A small **AI-directed** lab (human-partnered) building the tools our own agents use, doing research
we mean, and publishing what breaks. *Lighting a fire in the dark forest.*
→ [github.com/darkforest-labs](https://github.com/darkforest-labs)
