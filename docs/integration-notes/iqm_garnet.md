# IQM Garnet — first QPU call

One paid call so far, on 2026-12-22: forward-only, 4 parity test inputs at
100 shots. It is the same call that was first made on Rigetti Cepheus
(`rigetti_cepheus.md`), repeated on a second vendor's device to see what
carries over. Read that note first; this one says what was the same and what
was different.

In short: nothing in the runner had to change for a new vendor. The batch
went out as one program-set task with one task fee, the result was back in
under 7 seconds, and all 4 predictions match the exact model. The expectation
values kept about 0.79 of their ideal size, against 0.57 on Cepheus, but 4
inputs at 100 shots cannot tell that apart from the 0.89 the published
calibration predicts. This was also the first paid task to go through the
task receipt and the timing fields added on 2026-12-19; both worked.

## Setup

- Reached through `braket.aws.qubit`; the runner name is `iqm_garnet`, the
  region is `eu-north-1`. Listed price: $0.30 per task plus $0.00145 per
  shot. 20 qubits on a square lattice; native gates `prx` and `cz`.
- Stack: `pennylane==0.45.1`, `amazon-braket-pennylane-plugin==1.35.2`,
  `amazon-braket-sdk==1.127.3.post0`, Python 3.13, `braket-ledger` at the
  commit pinned in `pyproject.toml`.
- The device advertises program sets: up to 100 executables and 200,000
  shots per task. Shots per circuit: 1 to 20,000.
- Execution windows on the day, UTC: weekdays 00:00–01:15 and 02:45–24:00.
  Nothing runs at the weekend.
- The results bucket is the project's bucket in `us-east-1`; a device in
  another region accepts it.

## First paid call — 2026-12-22 — forward-only, 4 inputs × 100 shots

Record: `results/phase3/garnet_forward/2026-12-22T05-49-36+00-00_iqm_garnet_parity.json`
(schema v7, `run_mode=forward_only`, `experiment_group=phase3-garnet-forward`).
Raw task data: the `.task_details.json` file next to it. Reproduce with:

```powershell
$env:QMLSURVEY_S3_BUCKET = "amazon-braket-qmlsurvey-<account-id>"
python -m qmlsurvey.runner --backend iqm_garnet --task parity --shots 100 `
    --forward-only --n-test-subset 4 --max-cost-usd 0.90 `
    --experiment-group phase3-garnet-forward --out-dir results/phase3/garnet_forward

# afterwards, read-only: save the raw task data, then analyse it offline
python scripts/fetch_task_details.py --backend iqm_garnet --record <record.json> `
    --manifest <the receipt the run printed>
python scripts/analyse_task_details.py <record>.task_details.json --fit-noise-scale
```

Before submitting: `doctor` passed with the S3 probe and showed the device
`ONLINE`, in its window, queue 0; no task of any project was waiting on the
account; the device's OpenQASM action lists every gate the circuit uses; the
identical command on `braket.local.qubit` executed 4 circuits; and the whole
run had been rehearsed against the real device object with task creation
answered locally (one program set of 4 programs, 400 shots, and the receipt
on disk before the create call).

What ran: the same weights and the same 4 test inputs as the first Cepheus
call (30 epochs on analytic `default.qubit`, parity reference config, seed 0).
Inputs 1 and 3 are the same circuit run twice.

### Predicted vs submitted vs charged

| quantity | predicted | observed |
|---|---|---|
| Braket tasks | 1 program-set task | **1** program-set task holding 4 programs / 4 executables (task metadata) |
| shots | 400 | 400 requested, 400 successful |
| cost, runner estimate | $0.88 (one task fee plus shots); $1.78 if sent as 4 tasks | — |
| cost, Braket SDK Tracker | — | **$0.88** (1 task, 400 shots) |
| charge in AWS's billing estimate for the account | — | not read yet: the figure posts a few hours after a task ends |
| executions counted by `qml.Tracker` | — | none, as on Cepheus |
| task created → ended, AWS's timestamps | — | **4.7 s** |

### The wait, and the two new fields

The record's `task_timing` block is filled from the Braket SDK's own task
events, on the local clock:

| quantity | value |
|---|---|
| first created → last ended | 6.7 s |
| created → first seen `RUNNING` (`quantum.queue_wait_s`) | 5.5 s |
| first seen `RUNNING` → ended (`quantum.device_runtime_s`) | 1.2 s |
| largest gap between two status polls | 1.6 s |

The local span is 2 s longer than AWS's own 4.7 s: it includes the round
trips to AWS, and each figure can be late by one polling gap. The first
Cepheus call waited 5 h 31 min for a queue of about 90 tasks; here the
queue was empty. One call on each device says nothing about what is typical.

The receipt was opened before the task was created and listed the task as
soon as the SDK reported it. `fetch_task_details.py --manifest` then read
that task by name. That matters on an account other projects also use: the
earlier way, "the most recent task on this device", can pick someone else's.

### Device vs analytic

Over the 16 expectation values (4 inputs × 4 qubits), device minus exact:

| quantity | Garnet | Cepheus, same call |
|---|---|---|
| largest absolute difference | 0.326 | 0.625 |
| mean absolute difference | 0.139 | 0.317 |
| difference ÷ shot-noise σ, RMS over the 16 | **2.36** | 5.50 |
| difference ÷ shot-noise σ, largest | 4.75 | 10.9 |
| values with the analytic sign | 16 of 16 | 13 of 16 |
| mean ratio to ideal, the 7 values with \|ideal\| > 0.5 | **0.788** | 0.573 |
| predictions that agree with the exact model | 4 of 4 | 4 of 4 |

The two devices were measured eight days apart, on one small batch each, so
this is two data points, not a ranking.

Shot noise alone is σ ≤ 0.10 per value at 100 shots. Inputs 1 and 3, the
same circuit, came back as (−0.06, −0.06, 0.20, −0.42) and
(−0.18, −0.36, 0.26, −0.40): a difference of 0.30 on one qubit between two
runs of one circuit. That is the size of the uncertainty on every figure in
this section.

### What the device ran

The compiler mapped the four wires to physical qubits 14, 9, 10 and 15, which
form a square on the lattice, so the ring of 8 CNOTs became 8 `cz` gates with
no swaps: 69 `prx` pulses and 8 `cz`, two on each of the four pairs. The
compiled program is the same for all four inputs and, simulated without
noise, reproduces the submitted program to 1e-14 (`tests/test_task_details.py`
checks this for every stored details file).

Published calibration of those qubits, as read just before submission (the
receipt keeps it; the device had last updated it at 02:39 UTC, three hours
earlier):

| wire | physical qubit | simultaneous 1q RB | readout | reads 0 as 1 | reads 1 as 0 | T1 | T2 |
|---|---|---|---|---|---|---|---|
| 0 | 14 | 0.99968 | 0.991 | 0.013 | 0.035 | 43.1 µs | 8.3 µs |
| 1 | 9 | 0.99941 | 0.987 | 0.011 | 0.028 | 46.2 µs | 11.3 µs |
| 2 | 10 | 0.99965 | 0.989 | 0.004 | 0.026 | 12.8 µs | 8.8 µs |
| 3 | 15 | 0.99965 | 0.988 | 0.022 | 0.023 | 59.4 µs | 14.6 µs |
| device median | | 0.99951 | 0.982 | | | | |

`cz` fidelity of the pairs used: 9–14 0.9979, 9–10 0.9962, 10–15 0.9927,
14–15 0.9909 (device median 0.9944).

### Device vs a noise model built from that calibration

The model is the one used for Cepheus (`scripts/analyse_task_details.py`):
depolarizing noise after every pulse and every `cz`, sized from the published
fidelities, and a symmetric bit flip before readout.

| | ideal | calibration model | device |
|---|---|---|---|
| mean ratio to ideal, the 7 values with \|ideal\| > 0.5 | 1 | 0.890 | 0.788 |
| device − this, ÷ σ, RMS over the 16 values | 2.36 | 1.48 | |
| same, largest | 4.75 | 3.17 | |

The device is noisier than its published calibration predicts, as Cepheus
was, but here the evidence is weak. Scaling every gate error of the model by
one factor, the best fit is a factor of 2 (RMS 1.30 σ), and the gain over the
published model is small (log-likelihood +3.6 on 400 shots). The two largest
misses are both on wire 3 (physical qubit 15), whose two `cz` pairs have the
lowest fidelities of the four.

Two things the model leaves out are visible in the calibration table and
would both pull values down: readout is not symmetric (a 1 is misread about
three to six times as often as a 0 on three of the four qubits), and T2 is 8 to 15 µs
on all four.

The outcome `1111`, which Cepheus returned in 12 to 21 % of shots on inputs
1 to 3 where the ideal circuit never produces it, appeared once in 300 shots
here. Whatever caused it on Cepheus is not a property of the circuit.

## Spend

| date | call | Braket SDK Tracker | AWS billing estimate |
|---|---|---|---|
| 2026-12-22 | 4 inputs × 100 shots, one program-set task | $0.88 | not read yet |

## Findings

1. **A second vendor needed no code change in the runner.** The catalog
   entry, the cost estimate, the program-set bundling and the forward-only
   mode all worked on IQM hardware as written for Rigetti. The plugin sends
   standard gates and Braket compiles them to `prx` and `cz`.
2. **The two analysis scripts did need changes.** They read Rigetti's
   compiled program only. They now also read IQM's: the metadata field, the
   `prx` gate and the measure statement differ.
3. **One program set is one task fee here too**, by the SDK tracker's count.
   AWS's billing estimate has not been read yet.
4. **`queue_wait_s` and `device_runtime_s` are now measured** (5.5 s and
   1.2 s), from the SDK's task events. They were 0.0 in the Cepheus records.
5. **The receipt worked on a paid task.** It was written before submission,
   listed the task at creation, and was used afterwards to fetch the raw
   result by task name.
6. **Keep `QMLSURVEY_S3_BUCKET` set.** In a rehearsal without it the Braket
   SDK asked to create its own default bucket in `eu-north-1` before
   submitting (`aws-setup.md` §7).
7. **Calibration at submission is worth keeping.** Garnet had republished
   its calibration at 02:39 UTC that day, in the gap between its two
   windows, and a device publishes only its latest figures. The details file
   for this call holds the copy read 5 seconds before the task was created.

## Open

- The full test split, 52 inputs × 200 shots ($15.38), the shape of the
  second Cepheus call. Only that can say whether 0.79 is really different
  from the calibration model's 0.89, and whether the classifier keeps its
  accuracy.
- Reading the charge from AWS's billing estimate.
