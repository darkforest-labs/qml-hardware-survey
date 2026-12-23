# IQM Garnet — two QPU calls

Two paid calls, both on 2026-12-22 and both forward-only: 4 parity test
inputs at 100 shots, then the full test split, 52 inputs at 200 shots. They
are the two calls first made on Rigetti Cepheus (`rigetti_cepheus.md`),
repeated on a second vendor's device to see what carries over. Read that note
first; this one says what was the same and what was different.

In short: nothing in the runner had to change for a new vendor. Each batch
went out as one program-set task with one task fee, and each result was back
in under half a minute. All 52 predictions match the exact model (Cepheus: 51
of 52). The expectation values keep 0.83 of their ideal size, against 0.57 on
Cepheus, where the published calibration predicts 0.89; the device looks like
its calibration with gate errors about one and a half times larger. These
were also the first paid tasks to go through the task receipt and the timing
fields added on 2026-12-19. Both worked, and the timing showed a limit worth
knowing: the task state the SDK reports lags AWS's own timestamps.

## Setup

- Reached through `braket.aws.qubit`; the runner name is `iqm_garnet`, the
  region is `eu-north-1`. Listed price: $0.30 per task plus $0.00145 per
  shot. 20 qubits on a square lattice; native gates `prx` and `cz`.
- Stack: `pennylane==0.45.1`, `amazon-braket-pennylane-plugin==1.35.2`,
  `amazon-braket-sdk==1.127.3.post0`, Python 3.13, `braket-ledger` at
  commit `10fcac9` (the code released afterwards as 0.2.0).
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
| charge in AWS's billing estimate for the account | — | confirmed as part of the day's total, read 2026-12-23 (see Spend) |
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

The local span is 2 s longer than AWS's own 4.7 s. The second call, below,
shows the reason more clearly: the task state the SDK reports runs behind
AWS's timestamps. The first Cepheus call waited 5 h 31 min for a queue of about 90 tasks; here the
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

Two things the model leaves out are visible in the calibration table:
readout is not symmetric (a 1 is misread about three to six times as often as
a 0 on three of the four qubits), and T2 is 8 to 15 µs on all four. The
second call has enough shots to test the first of these; it does not explain
the gap.

The outcome `1111`, which Cepheus returned in 12 to 21 % of shots on inputs
1 to 3 where the ideal circuit never produces it, appeared once in 300 shots
here. Whatever caused it on Cepheus is not a property of the circuit.

## Second paid call — 2026-12-22 — the full test split, 52 inputs × 200 shots

Record: `results/phase3/garnet_forward/2026-12-22T06-08-10+00-00_iqm_garnet_parity.json`
(schema v7), with its `.task_details.json` next to it. Reproduce with:

```powershell
python -m qmlsurvey.runner --backend iqm_garnet --task parity --shots 200 `
    --forward-only --max-cost-usd 15.40 `
    --experiment-group phase3-garnet-forward --out-dir results/phase3/garnet_forward
```

Before submitting: the device was `ONLINE`, in its window, queue 0; the
identical command on `braket.local.qubit` executed 52 circuits; and a
rehearsal with task creation answered locally showed one program set of 52
programs and 10,400 shots, estimated at $15.38 ($30.68 as separate tasks).

What ran: the same weights, on all 52 test inputs, 18 minutes after the first
call. They are 14 distinct circuits, so most ran more than once (up to 8
times).

### Predicted vs submitted vs charged

| quantity | predicted | observed |
|---|---|---|
| Braket tasks | 1 | **1** program-set task holding 52 programs / 52 executables |
| shots | 10,400 | 10,400 requested, 10,400 successful |
| cost, runner estimate | $15.38 | |
| cost, Braket SDK Tracker | | **$15.38** |
| charge in AWS's billing estimate for the account | | confirmed as part of the day's total, read 2026-12-23 (see Spend) |
| task created → ended, AWS's timestamps | — | **9.3 s** |

### The wait: two clocks that disagree

| quantity | first call | second call |
|---|---|---|
| created → ended, AWS's task timestamps | 4.7 s | 9.3 s |
| created → `COMPLETED` first seen by the SDK (`task_timing.span_s`) | 6.7 s | 23.5 s |
| of that, before `RUNNING` was first seen (`quantum.queue_wait_s`) | 5.5 s | 9.9 s |
| of that, from `RUNNING` to `COMPLETED` (`quantum.device_runtime_s`) | 1.2 s | 13.7 s |
| largest gap between two status polls | 1.6 s | 1.3 s |

In the second call the SDK went on reporting `RUNNING` for 14 seconds after
the time AWS gives as the task's end, and first reported `RUNNING` at about
that time. The polls were at most 1.3 s apart and the two clocks agree on the
creation time to the second, so this is not a polling or clock artefact: the
state the API reports runs behind the task's own timestamps.

So the two fields are what the caller saw, not what the device did. The span
is the honest turnaround: the result could not be fetched before it. The
split is not a measurement of time on the device, and
`quantum.device_runtime_s` should not be read as one. For a wait of hours the
difference is nothing; for a task of seconds it is most of the figure. AWS's
own timestamps are in the `.task_details.json` file.

### Device vs analytic

208 ⟨Z⟩ values (52 inputs × 4 qubits).

| quantity | Garnet | Cepheus, same call |
|---|---|---|
| largest absolute difference | 0.286 | 0.548 |
| mean absolute difference | 0.102 | 0.249 |
| difference ÷ shot-noise σ, RMS over the 208 | **3.29** | 8.46 |
| difference ÷ shot-noise σ, largest | 8.57 | 23.3 |
| values with the analytic sign | 206 of 208 | 190 of 208 |
| mean ratio to ideal, the 121 values with \|ideal\| > 0.5 | **0.833** | 0.567 |
| test accuracy, device / analytic | **1.000** / 1.000 (52 of 52) | 0.981 / 1.000 (51 of 52) |
| predictions that agree | 52 of 52 | 51 of 52 |
| logit margin, median (analytic: 4.45) | 3.70 | 2.26 |
| logit margin, smallest (analytic: 1.60) | 0.86 | negative on one input |

The two values with the wrong sign both have an analytic value of −0.075 and
came back as 0.01 and 0.00. The ratio 0.833 has a standard error of 0.009
over the 121 values, so it is distinct from the first call's rough 0.79 only
in being better measured, and it is clearly below the calibration model's
0.89. Per wire the ratio is 0.86, 0.87, 0.86 and 0.79; the low one is again
wire 3, physical qubit 15.

The margins are about 0.85 of the analytic ones, where Cepheus halved them.
The input with the smallest analytic margin, the one Cepheus got wrong, kept
a positive margin here.

### What the device ran

The same placement as the first call: physical qubits 14, 9, 10 and 15, the
same compiled program (69 `prx`, 8 `cz`), and the same published calibration,
which the device had not updated in between. The compiled program is again
equivalent to the submitted one and the stored ⟨Z⟩ values again follow from
the raw counts (same tests).

### Device vs the calibration model

Same model as for the first call. The third column multiplies every gate
error by 1.5, the best single factor found by
`analyse_task_details.py --fit-noise-scale`.

| | ideal | calibration model | gate errors × 1.5 | device |
|---|---|---|---|---|
| mean ratio to ideal, the 121 values with \|ideal\| > 0.5 | 1 | 0.892 | 0.852 | 0.833 |
| device − this, ÷ σ, RMS over the 208 values | 3.29 | 1.41 | 1.21 | |
| mean total variation distance, device vs this | | 0.086 | 0.084 | |

Sampling alone would leave an RMS of 1.0 and a total variation distance of
0.071. The factor 1.5 raises the log-likelihood of the 10,400 shots by 38.5
over the published model, so it is real, but it does not close the gap.

Identical circuits agree with each other: their ⟨Z⟩ values scatter around
the mean of their group with an RMS of 0.96 in σ units, which is sampling
error.

**Readout does not explain the gap.** IQM publishes two readout errors per
qubit as well as one readout fidelity, and they do not agree: the fidelities
of the four qubits are 0.987 to 0.991, but one minus the mean of the two
errors is 0.976 to 0.985. Replacing the model's symmetric readout flip with
the two published errors moves the model's ratio from 0.892 to 0.887 and
does not improve the fit (log-likelihood −1.5). The missing error is in the
gates or in something the model has no term for, such as dephasing while a
qubit idles.

## Spend

| date | call | Braket SDK Tracker | AWS billing estimate |
|---|---|---|---|
| 2026-12-22 | 4 inputs × 100 shots, one program-set task | $0.88 | in the day's total, below |
| 2026-12-22 | 52 inputs × 200 shots, one program-set task | $15.38 | in the day's total, below |
| | **total on Garnet** | **$16.26** | |

AWS's billing estimate was read on 2026-12-23 (`rigetti_cepheus.md`, Spend,
describes how to read it for free). The account's Braket series was
unchanged up to its 09:25 UTC reading on 2026-12-22 and **$38.84** higher at
the next one, 15:25 UTC. The four paid calls of that day, the two here and
the two gradients of `training-on-qpu.md`, sum to **$38.835** by the SDK
tracker ($0.88 + $15.38 + $5.445 + $17.13), and their six tasks are the only
Braket tasks created in the account that day. So the day's charges agree
with the tracker to the cent as a total. The estimate posted once across all
four, so it does not confirm each charge separately.

## Findings

1. **A second vendor needed no code change in the runner.** The catalog
   entry, the cost estimate, the program-set bundling and the forward-only
   mode all worked on IQM hardware as written for Rigetti. The plugin sends
   standard gates and Braket compiles them to `prx` and `cz`.
2. **The two analysis scripts did need changes.** They read Rigetti's
   compiled program only. They now also read IQM's: the metadata field, the
   `prx` gate and the measure statement differ.
3. **One program set is one task fee here too**, by the SDK tracker's count,
   for 4 circuits and for 52. AWS's billing estimate, read 2026-12-23, agrees
   with the tracker for the day's four calls as a total (see Spend).
4. **All 52 predictions survive**, with margins at about 0.85 of the exact
   ones. On Cepheus eight days earlier it was 51 of 52 with margins halved.
5. **The expectation values keep 0.83 of their ideal size**, where the
   published calibration predicts 0.89 and Cepheus gave 0.57. One uniform
   factor of 1.5 on the gate errors is the best single correction, and it
   leaves a remainder. On Cepheus the factor was 2.
6. **The oddity of the first Cepheus call did not appear.** Garnet returned
   `1111` once in 300 shots on the three inputs where Cepheus returned it in
   12 to 21 %.
7. **Within a task the device is repeatable** to sampling error, as Cepheus
   was.
8. **`queue_wait_s` and `device_runtime_s` are filled, and are not what
   their names suggest for a short task.** They are the times at which the
   SDK saw the task's state change, and that state lags AWS's timestamps: 14
   seconds in the second call. Use `task_timing.span_s` as the turnaround and
   the details file for AWS's own times.
9. **The receipt worked on paid tasks.** It was written before submission,
   listed the task at creation, and was used afterwards to fetch each raw
   result by task name instead of by "the latest task on this device".
10. **Keep `QMLSURVEY_S3_BUCKET` set.** In a rehearsal without it the Braket
    SDK asked to create its own default bucket in `eu-north-1` before
    submitting (`aws-setup.md` §7).
11. **Calibration at submission is worth keeping.** Garnet had republished
    its calibration at 02:39 UTC that day, in the gap between its two
    windows, and a device publishes only its latest figures. The details
    files hold the copy read a few seconds before each task was created.

What this does *not* say: which device is better. Each was measured on one
day, on one placement of four qubits, with one small circuit; Cepheus's two
calls were on different qubits and Garnet's on the same four. It also says
nothing about training on either device: both calls are forward passes with
weights trained on a simulator.

## Open

Nothing. The charges were checked against AWS's billing estimate on
2026-12-23 (see Spend).
