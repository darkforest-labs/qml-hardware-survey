# Findings

What this project did and what it observed, April to December 2026, in one
place. Every section names the note, record or test that holds the evidence.
The few sentences that interpret instead of report begin with "Reading:".
Status: `v0.1.0`, written 2026-12-23. Dates are UTC. A free re-analysis of the
stored data, made on 2026-12-25, is in
[`reanalysis-2026-12-25.md`](reanalysis-2026-12-25.md); where it bears on a
statement below, a note dated 2026-12-25 says so.

**What kind of project this is.** An integration survey. One small hybrid
quantum-classical model was run through seven of the backends that can be
reached from one laptop by one library path (PennyLane, then Amazon Braket),
and what that took, cost and returned was written down. It is not a benchmark and it
makes no claim about how well quantum machine learning performs (see "What
this is not").

## In short

1. **One swap point reached seven backends.** The same model class ran on
   three local simulators, two cloud simulators and two QPUs from two
   vendors. The second QPU vendor needed no change to the model, the runner
   or the backend module.
2. **The work was around the swap point, not in it.** The package grew from
   683 lines to 2,580. Most of the growth is cost estimation, safeguards
   before a paid call, and record keeping.
3. **Cost was predictable once the billing unit was known, and the unit
   differs by device kind.** A cloud simulator charges per circuit with a
   3-second minimum. A QPU takes up to 100 circuits in one task for one task
   fee. The first estimate on each kind was wrong; all eight after that
   matched the SDK's cost tracker to the cent, and seven of those were also
   checked against AWS's billing estimate.
4. **Training on a QPU was not attempted.** One epoch of the smallest task
   would cost about $1,050 on the cheaper device. What was bought instead:
   forward passes of weights trained on a simulator, and one gradient.
5. **Both QPUs returned a usable forward pass.** 51 of 52 and 52 of 52
   predictions matched the exact model. The expectation values kept 0.57
   (Rigetti Cepheus) and 0.83 (IQM Garnet) of their ideal size. Both devices
   were noisier than their published calibration predicts.
6. **One gradient taken on each QPU pointed the right way.** Cosine with the
   exact gradient 0.955 and 0.991; sampling alone, on a simulator, gives
   0.991.
7. **Turnaround ranged from 5 seconds to 5.5 hours,** and the queue figures
   did not predict which. *(2026-12-25: the queue's history would have. A
   public minute-by-minute record shows that the device had cleared almost
   nothing for ten hours before that task was submitted; re-analysis,
   section A.)*
8. **The hybrid model did not beat a same-size classical network** on two of
   three tasks. On the third, parity, it did at the 30-epoch budget used
   here; most of that gap closes when the classical network is trained
   longer.
9. **Total spend: $44.51** over ten paid calls.

## Scope

| | |
|---|---|
| model | 4 qubits, 2 layers, 54 trainable parameters (46 on two-moons); classical encoder and decoder around a circuit of 4 `RY` encoding gates, 8 `Rot` gates and 8 CNOTs |
| tasks | 4-bit parity, two-moons, MNIST 0-vs-1 reduced to 4 features |
| backends run | `default.qubit`, `lightning.qubit`, `braket.local.qubit`; Braket SV1 and DM1; Rigetti Cepheus-1-108Q; IQM Garnet |
| in the catalog, never run | IQM Emerald, AQT Ibex-Q1, IonQ Forte-1 |
| paid calls | 10 (4 on the cloud simulators, 3 on each QPU), 138 Braket tasks |
| circuits and shots on hardware | 113 circuits and 22,200 shots on each QPU |
| spend | $44.51, by the Braket SDK's cost tracker |
| stored records | 19 run records, 2 gradient records, 6 files of raw task data, and the files of two simulator sweeps |
| tests | 93, run by CI on Python 3.10 to 3.13 on every push to `main` |
| period | first commit 2026-04-29; hardware calls 2026-12-14 and 2026-12-22 |
| software for the paid calls from October on | Python 3.13, PennyLane 0.45.1, `amazon-braket-pennylane-plugin` 1.35.2, `amazon-braket-sdk` 1.127.3 |

Everything on hardware is the parity task. Two-moons and MNIST ran on the
local simulators only.

## 1. What it took to connect each backend

**The swap point held.** `backends.get_device(backend, wires, shots)` returns a
PennyLane device and has three branches: PennyLane's own simulators, the
Braket local simulator, and `braket.aws.qubit` for every cloud simulator and
QPU. A Braket device is a catalog entry of about ten lines (name, ARN, price,
region). IQM Garnet ran on 2026-12-22 on an entry that had been in the
catalog since April, with no change to the model, the runner or the backend
module (`iqm_garnet.md`, finding 1).

**What a second vendor did change** was the offline analysis: IQM returns its
compiled program in a different metadata field, with a different native gate
(`prx`) and measure statement. The two analysis scripts were Rigetti-only
until then (`iqm_garnet.md`, finding 2).

**AWS setup** was one account, one service activation, one S3 bucket and one
IAM identity (`aws-setup.md`). One bucket in `us-east-1` served devices in
`us-west-1` and `eu-north-1`. Two things failed or nearly did:

- The bucket name must start with `amazon-braket-`. The first name chosen
  was rejected when the first task was created; nothing was charged
  (`sv1.md`, finding 1).
- If no bucket is named, the Braket SDK creates its own default bucket in
  the device's region before it submits. Seen in a rehearsal with every AWS
  write refused (`aws-setup.md` §7).

**What had to be built around the swap point.** The package was 683 lines in
the first commit, against a stated target of about 600. At `v0.1.0` it is
2,580 lines, plus 2,437 lines of scripts. The target was not met. Reading:
reaching a device was short, and running it responsibly was not. The
additions:

| addition | why it was needed |
|---|---|
| cost gate and estimator (`runner.py`, `catalog.py`) | the reference run would cost about $1,340 on SV1 and tens of thousands of dollars on a QPU; every paid run needs `--max-cost-usd`, and a confirmation at a prompt unless `--yes` is given |
| forward-only mode | training on a paid device was unaffordable, so weights are trained on a free simulator and only the test inputs go to the device |
| single-gradient tool (`gradient.py`) | the one piece of training that was affordable on hardware |
| receipts (`braket-ledger` manifest) | a session that dies while a task waits in a queue would otherwise lose a paid task; the first QPU call waited 5.5 hours |
| task timing (`timing.py`) | the record showed 0.0 seconds of queue for that 5.5-hour wait |
| device snapshot and program-set check | execution windows and bundling decide the wait and the price, and both are read live |
| raw task data and its offline analysis (scripts) | the plugin returns expectation values only; counts, compiled circuit and calibration have to be fetched separately |

**Friction in the libraries**, each observed and each with its workaround:

| what happened | where | what was done |
|---|---|---|
| PennyLane cannot differentiate a batched circuit by parameter shift (issue #4462, open at 0.45.1), so the model could not train on any finite-shot device | `local-sims.md` | `qml.transforms.broadcast_expand`: one circuit per input |
| on PennyLane 0.42 a finite-shot `default.qubit` run with PyTorch failed with "probabilities do not sum to 1" | `local-sims.md` | gone with the per-input path on 0.45 |
| `qml.specs` changed its return type between versions; the circuit fingerprint silently became zero gates | `local-sims.md` | read both shapes; no affected record was committed |
| setting shots on the device is deprecated in PennyLane 0.45, but the Braket plugin fixes its behaviour from that value | `local-sims.md` | shots on the QNode for PennyLane's simulators, in the constructor for Braket |
| plugin 1.36 returns a different class of device than 1.35 | `local-sims.md` | every paid call from October on was made on 1.35.2 (the June call on 1.33.7); 1.36 was tested locally only |
| readout noise given to the plugin's noise model is dropped without a warning | `local-sims.md` | the noise option has gate noise only |
| `qml.Tracker` counts nothing when the plugin sends a program set | `rigetti_cepheus.md` | task counts are read from the Braket SDK's tracker |
| the task state the SDK reports runs behind AWS's own task timestamps, by 14 seconds in one call | `iqm_garnet.md` | the record's span is the turnaround; the waiting and running split is not time on the device |
| the default thread pools of torch and OpenBLAS used up to 14 cores for circuits that run no faster on 2 | `local-sims.md` | a thread cap, stored in each record |

**The device list did not stand still.** Three of the devices in the April
catalog (TN1, IonQ Aria-1, Rigetti Ankaa-3) are retired. The execution
windows of three of the five QPUs moved between October and December.
IonQ Forte-1 was offline in June, online in October and offline in December
(`aws-setup.md` §8 to §10).

## 2. Cost: predicted and charged

All ten paid calls. "Tracker" is the Braket SDK's cost tracker. "Billing
estimate" is AWS's own month-to-date estimate for the service, read for free
from CloudWatch; it is per service, not per task, so a step is matched to a
call by its size and time.

| date | device | what ran | tasks | estimate | tracker | billing estimate |
|---|---|---|---|---|---|---|
| 2026-06-20 | SV1 | forward pass, 2 inputs × 100 shots | 2 | $0.00375 | **$0.0075** | not checked |
| 2026-10-04 | SV1 | 1 training epoch on 2 inputs, 100 shots | 120 | $0.45 | $0.45 | not checked |
| 2026-12-13 | SV1 | forward pass, 4 inputs × 100 shots | 4 | $0.015 | $0.015 | $0.03 for these two together |
| 2026-12-14 | DM1 | the same with injected gate noise | 4 | $0.015 | $0.015 | (as above) |
| 2026-12-14 | Cepheus | forward pass, 4 inputs × 100 shots | 1 | $1.37 (upper bound) | **$0.47** | $0.47 |
| 2026-12-14 | Cepheus | forward pass, 52 inputs × 200 shots | 1 | $4.72 | $4.72 | $4.72 |
| 2026-12-22 | Garnet | forward pass, 4 inputs × 100 shots | 1 | $0.88 | $0.88 | $38.84 for these four together, against $38.835 |
| 2026-12-22 | Garnet | forward pass, 52 inputs × 200 shots | 1 | $15.38 | $15.38 | (as above) |
| 2026-12-22 | Cepheus | one gradient, 57 circuits × 200 shots | 2 | $5.445 | $5.445 | (as above) |
| 2026-12-22 | Garnet | one gradient, 57 circuits × 200 shots | 2 | $17.13 | $17.13 | (as above) |
| | | **total** | **138** | | **$44.51** | $44.06 of it checked |

Observed:

- **A cloud simulator bills one task per circuit, each at a 3-second
  minimum** ($0.00375). The 120 tasks of the October call did 1.56 seconds of
  computing and were billed 360 seconds (`sv1.md`). The first estimate, in
  June, was half the charge because it ignored the task count; the estimator
  was changed, not the cap.
- **A training step is `B × (1 + 2 × 28)` circuits** for `B` inputs on this
  model: one forward circuit and two shifted circuits per circuit angle. The
  count was exact on SV1 (120 predicted, 120 billed) and on the local
  simulator at full scale (1,335,312 executions predicted and executed over
  the three training runs, `local-sims.md`).
- **A QPU bills one task fee per program set of up to 100 circuits,** plus
  shots. That is AWS's documented price; the first Cepheus call confirmed it
  ($0.47, where one fee per circuit would have been $1.37), and the estimate
  for that call had been the upper bound. From then on a forward-only batch,
  and later a gradient, was priced as a program set, and the run refused to
  start if the installed plugin would not bundle it. A training run is still
  priced at one fee per circuit.
- **A gradient is two tasks** (the forward circuit, then the 56 shifted
  circuits) on both QPUs.
- From December on, every paid call was first run as the identical command
  on the free local simulator, and every QPU call was rehearsed against the
  real device object with task creation blocked, which showed the task count
  before any money moved.

Not measured, computed from the same prices: one epoch on the parity
training set is 11,936 circuits at 200 shots, about $45 on SV1, about $1,050
on Cepheus and about $3,500 on Garnet. The 30-epoch reference run would be
about $1,340, $31,000 and $104,000. The smallest call on IonQ Forte-1 (4
inputs at its 100-shot minimum) would be $32.30.

The roadmap's caps did not hold as first written: Phase 3 went to $5.19
against $5 with its Cepheus calls and to $21.45 with Garnet, and the project
cap was raised from $25 to $35 and then to $45. Each was a decision made
before the call, with the cost stated.

## 3. Time

| what | time | source |
|---|---|---|
| 30 epochs of parity, analytic, `default.qubit` | 1.2 s | `local-sims.md` |
| the same on `lightning.qubit` | 33 s | `local-sims.md` |
| the same at 1,000 shots with parameter-shift gradients, `braket.local.qubit` | 147 min (356,572 executions at 25 ms) | `local-sims.md` |
| one task on SV1 or DM1, submitted one after another | 2.6 to 3.8 s each | `sv1.md`, `dm1.md` |
| Cepheus, 4 circuits, queue of about 90 | 5 h 31 min | `rigetti_cepheus.md` |
| Cepheus, 52 circuits, empty queue | 4 min 35 s | `rigetti_cepheus.md` |
| Garnet, 4 and 52 circuits, empty queue | 4.7 s and 9.3 s | `iqm_garnet.md` |
| one gradient, both tasks, Cepheus and Garnet, empty queues | 18 s and 32 s | `training-on-qpu.md` |

- During the 5.5-hour wait the task's reported queue position stayed at 91
  for more than five hours, 3 h 25 min of them inside an open execution
  window with the device `ONLINE`, while the queue grew from 91 to 114. The
  task then finished within three minutes. Neither the status nor the
  position showed progress before that.
- QPU times are AWS's own created-to-ended timestamps, except the gradient
  row, which is what the caller saw for two tasks in a row.
- No epoch was run on a QPU, so there is no measured time per epoch on
  hardware.
- These are single observations. Nothing here says what a typical wait is.

## 4. What came back

### Simulators

- `default.qubit` and `lightning.qubit` agree to six decimals of final loss
  on all three tasks (`local-sims.md`).
- Trained at 1,000 shots with parameter-shift gradients, `braket.local.qubit`
  reaches the same test accuracy as analytic training on parity and MNIST,
  and 53 of 60 against 54 of 60 on two-moons (one run each).
- SV1 at 100 shots is the exact simulator plus sampling error: the
  differences have an RMS of 0.99 in units of shot noise (`sv1.md`).
- DM1 with an injected noise model agrees with the local density-matrix
  simulator running the same model (RMS 0.70 in the same units, `dm1.md`).

### The forward pass on hardware

Weights trained for 30 epochs on the exact simulator; all 52 parity test
inputs at 200 shots; 208 expectation values per device.

| quantity | Cepheus, 2026-12-14 | Garnet, 2026-12-22 |
|---|---|---|
| predictions matching the exact model | 51 of 52 | 52 of 52 |
| expectation values with the right sign | 190 of 208 | 206 of 208 |
| size of the large expectation values, relative to ideal | 0.567 | 0.833 |
| the same, predicted from the device's published calibration | 0.745 | 0.892 |
| factor on the gate errors that fits best | 2 | 1.5 |
| logit margin, median (exact: 4.45) | 2.26 | 3.70 |
| repeats of one circuit inside the task agree to sampling error | yes | yes |
| native gates per circuit | 56 `rx`, 76 `rz`, 8 `cz` | 69 `prx`, 8 `cz` |

- **Both devices were noisier than their published calibration predicts,**
  by a model that puts depolarizing noise after every pulse and every `cz`
  (none on the virtual `rz`) and a bit flip before readout. One factor on
  the gate errors brings the predicted shrink close to the measured one
  (0.579 against 0.567 on Cepheus, 0.852 against 0.833 on Garnet). It
  improves the fit to the outcome counts only partly, least on Garnet, and
  leaves a remainder on both.
- **One prediction of 52 changed where 43 % of the signal was lost.** On
  Cepheus the changed prediction is the input with the smallest margin.
  Reading: at this size the classification is more robust than the numbers
  behind it.
- **The first Cepheus call showed an error that was nearly absent in its
  second call and absent on Garnet.** On three of four inputs it returned
  the outcome `1111`, which the ideal circuit does not produce, in 12 to
  21 % of shots: one qubit read 1 instead of 0 when the others read 1. Three
  explanations were tested offline and
  none fits; the cause is not identified (`rigetti_cepheus.md`, findings 5
  and 6).
- **The compiled circuits are equivalent to the submitted ones** (same
  outcome distribution to 1e-14 when simulated), and the stored expectation
  values follow from the raw counts. Both are tests over every stored file.
- **A device publishes only its latest calibration.** From the Garnet calls
  on, the copy read seconds before each task is kept with the raw data. For
  the two Cepheus forward passes it was read after the task, minutes after
  the device had republished it.

### One gradient on hardware

One parameter-shift gradient of the loss, at the initial weights, for one
training input: 57 circuits at 200 shots (`training-on-qpu.md`).

| quantity | sampling alone (simulator, 20 samples) | Cepheus | Garnet |
|---|---|---|---|
| cosine with the exact gradient, all 54 parameters | 0.991 (0.979 to 0.997) | 0.955 | 0.991 |
| the same, the 24 circuit weights only | 0.967 (0.935 to 0.983) | 0.792 | 0.938 |
| length relative to the exact gradient | 1.01 | 0.825 | 0.897 |
| large entries with the right sign | 15 of 15 | 15 of 15 | 15 of 15 |

- The roadmap expected a hardware gradient to be dominated by shot noise. At
  this size it is not: Garnet's cannot be told from a noiseless simulator's
  by direction, and Cepheus's is worse than sampling explains.
- Device noise shortens the gradient more than it turns it, and the
  derivatives shrink by about the factor the forward pass does (0.65 and
  0.83 of the exact Jacobian's length).
- A noise model fitted only to each device's forward pass, using nothing
  from the gradient calls, predicted 11 of the 12 figures compared; the
  exception is Cepheus's circuit weights.
- Each recorded gradient can be rebuilt by hand from the stored counts
  (`scripts/analyse_gradient.py`, tested).

This is one gradient per device. No optimizer step was taken on hardware.

## 5. The hybrid model next to a classical network

Every run record holds a classical network with one hidden layer and about
the same number of parameters, trained on the same data for the same number
of epochs (30 in the reference runs). The two gradient records hold none. On
the exact simulator (`results/SUMMARY.md`):

| task | hybrid model, test accuracy | classical network, test accuracy | parameters |
|---|---|---|---|
| parity | 1.000 | 0.673 | 54 / 51 |
| two-moons | 0.900 | 0.917 | 46 / 42 |
| MNIST 0 vs 1 | 1.000 | 1.000 | 54 / 51 |

Two things a reader should know about the parity row:

- **It is a comparison at a fixed training budget.** Trained for 100 epochs
  or more with everything else unchanged, the same classical network reaches
  0.962 (50 of 52) and stays there to 1,000 epochs, while the hybrid model
  stays at 1.000. On two-moons both reach 1.000 by 100 epochs. This was
  checked on 2026-12-23 with
  `python -m qmlsurvey.runner --backend default.qubit --task parity --epochs 100`
  (free, seconds); those records are not stored.
- **The parity data has 16 distinct inputs,** drawn 256 times, so the train
  and test splits share inputs. Test accuracy there measures fitting a truth
  table, not generalisation.

One seed, one run per cell. Nothing run on hardware bears on this
comparison: the devices evaluated weights that a simulator had trained.

A separate free sweep on the simulator measured how the variance of the
circuit-weight gradient falls as the circuit grows: from 1.7e-3 at 2 qubits
and 1 layer to 5.1e-7 at 12 qubits and 4 layers, with the reference circuit
at 6.6e-5 (`local-sims.md`). It describes this circuit family on one batch.

## 6. What was not done, and what went wrong

- **No training on a QPU.** The roadmap's Phase 4 began as five epochs on
  hardware and was cut to one gradient when the circuit count was worked out.
- **Three of the five QPUs in the catalog were never run.** IonQ Forte-1 was
  offline at most checks and would have cost $32.30 for the smallest call.
  IQM Emerald and AQT Ibex-Q1 were not attempted; the budget went to two
  devices.
- **Hardware results are for one task** (parity) and one circuit shape.
- **The code-size target was missed** by a factor of four (section 1).
- **The README promised a device-picking rubric that was never written.**
  The line was removed at `v0.1.0`.
- **Statements that were wrong and were corrected** along the way: a
  15-second simulator minimum (it is 3); a cost estimator that ignored the
  task count; QPU cost columns that assumed one fee per circuit; queue fields
  that read 0.0 for a 5.5-hour wait; a claim that the timing fields could be
  late by at most one polling gap (the reported state lags by more); and a
  guess that Garnet's asymmetric readout explained its extra noise (tested,
  it does not).
- **Open questions the data cannot answer:** what caused the error in the
  first Cepheus call; why that task waited 5.5 hours at an unchanged queue
  position; and what the noise beyond the published calibration is on either
  device.
  *(2026-12-25, from the re-analysis. The wait: a public queue record shows a
  stretch of 15 h 25 min in which the device's queue count fell by five in
  all, with the device reporting `ONLINE` for all of it but a scheduled
  two-hour pause; why it was not executing is still unknown. The first
  call's error:
  still unexplained, but an error that depends on what other qubits hold also
  describes held-out circuits of the two later Cepheus tasks, on other
  qubits. The extra noise: on both devices a fitted readout model describes
  held-out circuits better, and coherent error terms did not carry over to
  held-out circuits; what turned the Cepheus gradient is not identified.)*
- **Two of the ten charges were not checked against AWS's billing estimate**
  (June and October, $0.46 together), and the four of 2026-12-22 were checked
  as one total. No invoice was read.

## What this is not

- **Not a benchmark and not a ranking of the two QPUs.** Each device was
  measured on one or two days, on one placement of four qubits per call,
  with one small circuit. Cepheus's three calls used three different sets of
  qubits; Garnet's used the same four.
- **Not a claim about quantum machine learning.** The model is 4 qubits and
  simulates exactly in a second on a laptop. The tasks were chosen to be
  easy to diagnose.
- **Not evidence that this model trains on hardware.** One gradient at the
  initial weights is not a training run.
- **Not general.** The statements here are about one small hybrid model, on
  these two QPUs and five simulators, through PennyLane and Amazon Braket, at
  the software versions and on the dates given. Prices, device lists,
  execution windows and published calibrations all changed during the
  project.
- **Not statistically powered.** One seed. Most hardware figures are a
  single task; where a spread is given it is over circuits or shots inside
  that task.

## How it was made

The code, runs and notes were produced by the repository owner working with
AI coding agents (Claude models; the commit trailers say which). Each
hardware call was approved by the owner beforehand with its cost stated.

## Where to check each claim

| claim | evidence |
|---|---|
| the run-level figures in sections 2 to 5 | `results/` (one JSON per run), summarised by `scripts/rollup.py` into `results/SUMMARY.md` |
| per-device detail | `docs/integration-notes/` (`local-sims`, `sv1`, `dm1`, `rigetti_cepheus`, `iqm_garnet`, `training-on-qpu`, `aws-setup`) |
| circuit counts per training step and per forward pass | `tests/test_finite_shots.py`, `tests/test_forward_only.py` |
| compiled circuit equals submitted circuit; stored values follow from raw counts | `tests/test_task_details.py` over `results/phase3/**/*.task_details.json` |
| recorded hardware gradients follow from raw counts | `tests/test_gradient_analysis.py` over `results/phase4/gradient/` |
| the cost estimates, the cap stopping a run, and the receipt | `tests/test_smoke.py`, `tests/test_forward_only.py`, `tests/test_receipt.py` |
| the noise-model comparisons | `python scripts/analyse_task_details.py <file>.task_details.json --fit-noise-scale` |
| the same results as flat tables | `python scripts/build_hf_dataset.py` (19 runs) |
| the notes dated 2026-12-25 | `docs/reanalysis-2026-12-25.md`; scripts, outputs and commands in `analysis/`; `tests/test_analysis_scripts.py` |

Reproducing the free parts needs no AWS account:
`pip install -e .[dev,braket]`, then `python -m pytest` and the commands in
the README. Reproducing a paid call needs the setup in `aws-setup.md` and
should not be expected to return the same numbers: the devices are
recalibrated often.
