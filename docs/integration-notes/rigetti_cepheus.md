# Rigetti Cepheus-1-108Q — first QPU calls

Two paid calls, both on 2026-12-14 and both forward-only: 4 parity test
inputs at 100 shots, made to learn how a QPU batch is submitted and charged,
and then the full test split, 52 inputs at 200 shots. Read `sv1.md` for the
forward-only mode and `dm1.md` for the gate-noise prediction these are
compared against.

In short: a batch goes out as one program-set task with one task fee; the
classifier's predictions survive (4 of 4, then 51 of 52); the expectation
values shrink to about 0.57 of their ideal size in both calls, on different
qubits, where the published calibration predicts 0.75; and turnaround was
5.5 hours once and under 5 minutes once.

## Setup

- Reached through `braket.aws.qubit`; the runner name is `rigetti_cepheus`,
  the region is `us-west-1`. Listed price: $0.30 per task plus $0.000425 per
  shot.
- Stack: `pennylane==0.45.1`, `amazon-braket-pennylane-plugin==1.35.2`,
  `amazon-braket-sdk==1.127.3.post0`, Python 3.13.
- The device advertises Braket *program sets* (up to 100 executables per
  task). Plugin 1.35.2 packs a batch of circuits into one program set and
  makes a single `run` call when the device supports them.
- Execution windows on the day, UTC: 00:00–02:00, 04:00–14:00, 16:00–24:00.

## First paid call — 2026-12-14 — forward-only, 4 inputs × 100 shots

Record: `results/phase3/cepheus_forward/2026-12-14T07-27-47+00-00_rigetti_cepheus_parity.json`
(schema v5, `run_mode=forward_only`, `experiment_group=phase3-cepheus-forward`).
Raw task data: the `.task_details.json` file next to it (counts per input,
the submitted and the compiled program, timing, calibration, queue samples).
Reproduce with:

```powershell
$env:QMLSURVEY_S3_BUCKET = "amazon-braket-qmlsurvey-<account-id>"
python -m qmlsurvey.runner --backend rigetti_cepheus --task parity --shots 100 `
    --forward-only --n-test-subset 4 --max-cost-usd 1.40 `
    --experiment-group phase3-cepheus-forward --out-dir results/phase3/cepheus_forward

# afterwards, read-only: save the raw task data, then analyse it offline
python scripts/fetch_task_details.py --backend rigetti_cepheus --record <record.json>
python scripts/analyse_task_details.py <record>.task_details.json --scan-coherent-errors
```

Before submitting: `doctor` passed with the S3 probe and showed the device
`ONLINE`, in its window, queue 88; the identical command on
`braket.local.qubit` executed 4 circuits; and the program-set path had been
rehearsed offline against the real device object with task creation blocked.

What ran: the weights were trained for 30 epochs on analytic `default.qubit`
(parity reference config, seed 0; test accuracy 1.000), then the **first 4
test inputs** were evaluated on Cepheus at shots=100. Their bit patterns are
1001 (label 0), 1011, 1101 and 1011 again (label 1), so inputs 1 and 3 are the
same circuit run twice.

### Predicted vs submitted vs charged

| quantity | predicted | observed |
|---|---|---|
| Braket tasks | 1 if the batch goes out as a program set, 4 if not | **1** program-set task holding 4 programs / 4 executables (task metadata) |
| shots | 400 | 400 requested, 400 successful |
| cost, Braket SDK Tracker | $0.47 for one task, $1.37 for four (the runner's estimate at the time was the $1.37 upper bound) | **$0.47** (1 task, 400 shots) |
| cost by AWS's documented price for a program set | one task fee plus shots | **$0.47** |
| charge in AWS's billing estimate for the account (read 2026-12-19, see Spend) | — | **$0.47** |
| executions counted by `qml.Tracker` | — | none; it records nothing on the program-set path |
| task created → ended | — | **5 h 31 min** (19,875 s) |

The SDK Tracker prices a QPU task as one task fee plus shots by construction.
Its $0.47 follows from "one task was created"; it is not a reading of what AWS
charged. The price itself is documented: "With program sets, you pay only one
per-task fee plus per-shot fees based on the total shots across all programs"
([Running multiple programs](https://docs.aws.amazon.com/braket/latest/developerguide/braket-batching-tasks.html),
read 2026-12-14). The bill is the remaining confirmation.

### The wait

Queue depth and this task's queue position, UTC (all rows are in the task
details file):

| time | device | queue depth | this task |
|---|---|---|---|
| 00:10 | ONLINE | 80 | — |
| 01:42 | ONLINE | 88 | — |
| 01:55:53 | ONLINE | 90 | — (device snapshot in the record) |
| 01:56:27 | | | created |
| 02:08 | PAUSED (window closed 02:00) | 91 | QUEUED, position 91 |
| 05:19 | ONLINE (window open since 04:00) | 99 | QUEUED, position 91 |
| 07:04 | ONLINE | 114 + 1 priority | QUEUED, position 91 |
| 07:24:50 | ONLINE | 114 + 1 priority | QUEUED, position 91 |
| 07:27:42 | | | ended, COMPLETED |
| 07:34:51 | ONLINE | 0 | |

About an hour before the first row the queue had been 24.

### Device vs analytic

16 ⟨Z⟩ values (4 inputs × 4 qubits) from Cepheus next to the analytic,
noiseless `default.qubit` values for the same weights.

| quantity | Cepheus | DM1, median gate noise | SV1, no noise |
|---|---|---|---|
| largest absolute difference | 0.625 | 0.312 | 0.228 |
| mean absolute difference | 0.317 | 0.132 | 0.048 |
| difference ÷ shot-noise σ, RMS over the 16 | **5.50** | 3.57 | 0.99 |
| difference ÷ shot-noise σ, largest | 10.9 | 10.2 | 2.42 |
| values with the analytic sign | 13 of 16 | 16 of 16 | 16 of 16 |
| test accuracy, device / analytic | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| predictions that agree | 4 of 4 | 4 of 4 | 4 of 4 |

All three columns are the same 4 inputs and weights at 100 shots
(`dm1.md`, `sv1.md`). σ is `sqrt((1 − ⟨Z⟩²) / 100)` from the analytic value.
The three wrong signs are all on wire 2, on inputs 1 to 3.

### What the device ran

From the compiled program Rigetti returns with the result:

- Wires 0–3 were placed on physical qubits **100, 99, 90, 91**, which form a
  4-cycle, so the CNOT ring needed no SWAPs.
- 140 native gates for the 36 gates as written: 56 `rx` pulses, 76 `rz`
  (virtual), 8 `cz` (two on each of the pairs 99–100, 90–99, 90–91, 91–100).
- The same parametric program was used for all 4 inputs; only the 28 angles
  differ.
- **The compilation is equivalent to what was submitted.** Simulated without
  noise, the compiled program and the submitted program give the same outcome
  distribution to 1e-14 for every input.
- **The stored ⟨Z⟩ values follow from the raw counts.** Recomputing them from
  the counts gives the record's values, so the plugin's conversion of a
  program-set result and the wire order are right.

Both checks are pinned by `tests/test_task_details.py`.

Published calibration of those qubits (properties updated 07:32 UTC, four
minutes after the task ended):

| wire | physical qubit | simultaneous 1q RB | readout | T1 | T2 |
|---|---|---|---|---|---|
| 0 | 100 | 0.99698 | 0.984 | 19.8 µs | 14.9 µs |
| 1 | 99 | 0.99853 | 0.987 | 30.6 µs | 29.7 µs |
| 2 | 90 | 0.99868 | 0.996 | 46.2 µs | 19.9 µs |
| 3 | 91 | 0.99631 | 0.976 | 30.7 µs | 11.3 µs |
| device median | | 0.99663 | 0.968 | | |

CZ fidelity: 99–100 0.9948, 90–99 0.9902, 90–91 0.9899, 91–100 0.9882; device
median 0.9857. The compiler chose qubits at or above the median on every
figure except one qubit's one-qubit fidelity.

### Device vs a noise model built from that calibration

`scripts/analyse_task_details.py` simulates the compiled program on the local
density-matrix simulator with depolarizing noise after every `rx` pulse and
every `cz`, and a bit flip before readout, each taken from the table above
(conversions in the script's docstring). This model has readout error and
acts on the native gates, which the DM1 run could not do.

| | ideal | calibration model | device |
|---|---|---|---|
| mean ratio to ideal, the 7 values with \|ideal\| > 0.5 | 1 | 0.745 | 0.573 |
| device − this, ÷ σ, RMS over the 16 values | 5.50 | 2.65 | |
| same, input 0 only | | 0.97 | |
| same, inputs 1 to 3 | | 3.00 | |

Share of the 100 shots on three outcomes (bit *j* is wire *j*):

| input | outcome | ideal | calibration model | device |
|---|---|---|---|---|
| 0 | 0000 | 0.907 | 0.700 | 0.63 |
| 1 | 1101 | 0.571 | 0.450 | 0.15 |
| 1 | 0011 | 0.252 | 0.213 | 0.20 |
| 1 | 1111 | 0.000 | 0.008 | 0.14 |
| 2 | 1101 | 0.570 | 0.450 | 0.18 |
| 2 | 0011 | 0.316 | 0.262 | 0.21 |
| 2 | 1111 | 0.000 | 0.007 | 0.21 |
| 3 | 1101 | 0.571 | 0.450 | 0.21 |
| 3 | 0011 | 0.252 | 0.213 | 0.17 |
| 3 | 1111 | 0.000 | 0.008 | 0.12 |

The extra weight on 1111 is conditional. Counting shots by what wires 0, 1
and 3 read:

| input | wires 0, 1, 3 read | shots | of those, wire 2 read 1 | calibration model |
|---|---|---|---|---|
| 1 | 1, 1, 1 | 29 | 14 (48 %) | 2 % |
| 2 | 1, 1, 1 | 39 | 21 (54 %) | 2 % |
| 3 | 1, 1, 1 | 33 | 12 (36 %) | 2 % |
| 1 | 0, 0, 1 | 22 | 20 (91 %) | 97 % |
| 2 | 0, 0, 1 | 21 | 21 (100 %) | 98 % |
| 3 | 0, 0, 1 | 18 | 17 (94 %) | 97 % |

Wire 2 reads 1 where it should read 0 when wires 0 and 1 read 1, and reads
correctly when they read 0.

### Findings

1. **A batch goes out as one task.** 4 circuits were submitted as a single
   program-set task of 4 executables and 400 shots, as the offline rehearsal
   predicted. On SV1 and DM1 the same 4 circuits are 4 tasks.
2. **The charge is $0.47: one task fee plus 400 shots.** That is AWS's
   documented price, what the SDK Tracker reports and, read on 2026-12-19,
   the amount by which AWS's billing estimate rose after the call (see
   Spend). From schema v6 the runner prices a forward-only QPU batch that
   fits in one program set that way, and refuses to submit if the installed
   plugin would not bundle it. Training runs keep the one-fee-per-circuit
   upper bound.
3. **The wait was 5.5 hours, and the queue figures did not explain it.** The
   task's reported position stayed at 91 from 02:08 until 07:24:50, including
   3 h 25 min of open execution window with the device `ONLINE` at every
   check, while the queue grew from 91 to 114. The task then finished within
   three minutes and the whole queue was empty seven minutes after that. An
   `ONLINE`, in-window device is not necessarily executing tasks, and queue
   position gave no sign of progress until it was over.
4. **The classification survived; the expectation values did not.** All 4
   predictions match the analytic model, but the 16 ⟨Z⟩ values are 5.5
   shot-noise σ RMS from the analytic ones, against 3.57 for the gate-noise
   floor run on DM1.
5. **The published calibration accounts for one input and not the other
   three.** On input 0, whose ideal state is 91 % a single bit string, the
   calibration model lands within sampling error of the device (RMS 0.97).
   On inputs 1 to 3, whose ideal state is split between 1101 and 0011, the
   device puts 12 to 21 of 100 shots on 1111, an outcome the ideal circuit
   and the model both give under 1 %, while 1101 falls to 15–21 from the
   model's 45. That flips the sign of ⟨Z⟩ on wire 2 (physical qubit 90, the
   best of the four on paper). Inputs 1 and 3 are the same circuit and agree with each
   other within sampling error, so the pattern repeated inside the task.
6. **The cause is not identified.** Three things were checked offline
   (`analyse_task_details.py --scan-coherent-errors`). No relabelling of the
   wires fits the counts better than the stated one. The error depends on the
   other wires (table above), which an independent bit flip or readout error
   on wire 2 would not. And adding one coherent error to the calibration
   model, a conditional-phase error on any one `cz` pair or a phase error on
   any one wire, with its size fitted to the counts, still leaves a total
   variation distance of 0.23 to 0.44 on inputs 1 to 3, where sampling alone
   would leave about 0.12. Crosstalk, leakage, state-dependent readout and
   errors on more than one gate were not tested, and 400 shots would not
   separate them.
7. **`queue_wait_s` and `device_runtime_s` in the record are 0.0 because they
   are not populated**, not because there was no wait. The record's
   `wall_time_s` (19,882 s) is almost entirely queue. Timing is in the task
   details file. *(From schema v7, 2026-12-19, the runner fills both fields
   from the Braket SDK's task events and adds a `task_timing` block; see
   `src/qmlsurvey/timing.py`. These two records predate that.)*

What this does *not* say: anything about accuracy (4 inputs, 3 distinct
circuits), or about this device in general (one task, one qubit placement,
one calibration cycle, 100 shots per input).

## Second paid call — 2026-12-14 — the full test split, 52 inputs × 200 shots

Record: `results/phase3/cepheus_forward/2026-12-14T18-41-40+00-00_rigetti_cepheus_parity.json`
(schema v6), with its `.task_details.json` next to it. Reproduce with:

```powershell
python -m qmlsurvey.runner --backend rigetti_cepheus --task parity --shots 200 `
    --forward-only --max-cost-usd 4.75 `
    --experiment-group phase3-cepheus-forward --out-dir results/phase3/cepheus_forward
```

Before submitting: `doctor` passed with the S3 probe and showed the device
`ONLINE`, in its window, queue 0; the identical command on
`braket.local.qubit` executed 52 circuits; an offline rehearsal with task
creation blocked showed one program set of 52 executables and 10,400 shots;
and the runner, which now prices such a batch as one task, estimated $4.72
($20.02 if the circuits were sent as separate tasks) and confirmed that the
installed plugin would bundle them.

What ran: the same weights, on all 52 test inputs. They are 14 distinct bit
patterns, so most circuits ran more than once (up to 8 times).

### Predicted vs submitted vs charged

| quantity | predicted | observed |
|---|---|---|
| Braket tasks | 1 | **1** program-set task holding 52 programs / 52 executables |
| shots | 10,400 | 10,400 requested, 10,400 successful |
| cost, runner estimate and AWS's documented price | $4.72 | |
| cost, Braket SDK Tracker | | **$4.72** |
| charge in AWS's billing estimate for the account (read 2026-12-19, see Spend) | | **$4.72** |
| task created → ended | — | **4 min 35 s** (274.5 s) |

The queue was empty at submission. The task was at position 1 for about two
minutes, `RUNNING` for two to three, and done.

### Device vs analytic

208 ⟨Z⟩ values (52 inputs × 4 qubits).

| quantity | observed |
|---|---|
| largest absolute difference | 0.548 |
| mean absolute difference | 0.249 (first call: 0.317) |
| difference ÷ shot-noise σ, RMS over the 208 | 8.46 |
| difference ÷ shot-noise σ, largest | 23.3 |
| values with the analytic sign | 190 of 208 |
| test accuracy, device / analytic | 0.981 / 1.000 (51 and 52 of 52) |
| predictions that agree | 51 of 52 |

σ is smaller at 200 shots, so the RMS in σ units is not comparable with the
first call's 5.50; the absolute differences are. All 18 values with the wrong
sign have an analytic magnitude of 0.25 or less; none of the 135 values above
0.3 changed sign. The one changed prediction is input 18 (bit pattern 0011,
label 0), the input with the smallest analytic logit margin in the test split
(1.60, against a median of 4.45). Across the split the device's margins are
about half the analytic ones (median 2.26).

### What the device ran

- **Different qubits from the first call.** Wires 0–3 were placed on physical
  qubits 7, 6, 15, 16, again a 4-cycle with no SWAPs, and the native gate
  counts are the same: 56 `rx`, 76 `rz`, 8 `cz`.
- The compiled program is again equivalent to the submitted one, and the
  stored ⟨Z⟩ values again follow from the raw counts (same tests).

Published calibration (properties updated 18:32 UTC, four minutes before
submission):

| wire | physical qubit | simultaneous 1q RB | readout | T1 | T2 |
|---|---|---|---|---|---|
| 0 | 7 | 0.99828 | 0.970 | 53.7 µs | 23.4 µs |
| 1 | 6 | 0.99814 | 0.982 | 26.9 µs | 17.9 µs |
| 2 | 15 | 0.99734 | 0.978 | 31.3 µs | 14.3 µs |
| 3 | 16 | 0.99799 | 0.983 | 27.9 µs | 14.6 µs |
| device median | | 0.99656 | 0.966 | | |

CZ fidelity: 6–7 0.9940, 6–15 0.9917, 15–16 0.9889, 7–16 0.9843; device
median 0.9859.

### Device vs the calibration model

Same model as for the first call, built from the table above. The third
column is that model with every gate-error probability multiplied by 2, the
best single factor found by `analyse_task_details.py --fit-noise-scale`.

| | ideal | calibration model | gate errors × 2 | device |
|---|---|---|---|---|
| mean ratio to ideal, the 121 values with \|ideal\| > 0.5 | 1 | 0.745 | 0.579 | 0.567 |
| device − this, ÷ σ, RMS over the 208 values | 8.46 | 2.44 | 1.34 | |
| mean total variation distance, device vs this | | 0.152 | 0.118 | |

Sampling alone would leave a total variation distance of 0.089.

Identical circuits agree with each other: their ⟨Z⟩ values scatter around the
mean of their group with an RMS of 1.04 in σ units, which is sampling error.

The conditional error of the first call is nearly absent. On the label-1
inputs, pooled, wires 0, 1, 3 read 1, 1, 1 in 1,827 shots, and wire 2 read 1
in 153 of them (8.4 %, model 3.8 %). In the first call it was 36 to 54 %.

### Findings

1. **One task again, and the estimate was exact.** 52 circuits, one
   program-set task, $4.72 estimated and $4.72 on the SDK Tracker.
2. **Turnaround was under five minutes with an empty queue.** The 5.5 hours
   of the first call came from the device not executing, not from the method.
3. **51 of 52 predictions survive.** The one that does not is the input with
   the smallest margin. Margins are roughly halved everywhere.
4. **The expectation values shrink by the same amount as in the first call.**
   0.567 of ideal here, 0.573 there, on different qubits eleven hours apart,
   with the calibration model predicting 0.745 both times.
5. **The device looks roughly like its published calibration with gate errors
   doubled.** One factor of 2 on every gate error brings the model's shrink to
   0.579 and its distance from the device most of the way to sampling error
   (RMS 2.44 → 1.34 σ, total variation 0.152 → 0.118 against 0.089), not all
   the way. The same factor also matches the first call's average shrink
   (0.575 against 0.573) but not its outcome pattern. The factor is relative
   to this model, which already charges a per-Clifford fidelity per pulse.
6. **The first call's conditional error did not recur.** It belonged to those
   four qubits or to that moment, minutes after the device resumed from hours
   without executing. Which of the two is not established.
7. **Within a task the device is repeatable** to sampling error.

What this does *not* say: how the device behaves on other circuits, on other
days or on other qubits (two tasks, two placements, one day), or anything
about training on it.

## Spend

- 2026-12-14 forward-only call, 4 inputs × 100 shots: **$0.47**.
- 2026-12-14 forward-only call, 52 inputs × 200 shots: **$4.72**.
- Both figures are one task fee plus shots: the Braket SDK Tracker and AWS's
  documented program-set price agree, and so does AWS's billing estimate
  (below).
- Phase-3 cumulative: **$5.19** against the $5.00 cap. The second call was
  approved in advance with that total stated.

### Checked against AWS's billing estimate — read 2026-12-19

CloudWatch publishes an account's month-to-date estimated charges per service
(namespace `AWS/Billing`, metric `EstimatedCharges`, region `us-east-1`, on
accounts with billing alerts enabled). Reading it costs nothing, unlike the
Cost Explorer API ($0.01 per request).

```powershell
aws cloudwatch get-metric-statistics --region us-east-1 --namespace AWS/Billing `
    --metric-name EstimatedCharges --statistics Maximum --period 3600 `
    --dimensions Name=ServiceName,Value=AmazonBraket Name=Currency,Value=USD `
    --start-time 2026-12-14T00:00:00Z --end-time 2026-12-15T06:00:00Z
```

The Braket series has three steps on 2026-12-14 and no others that day:

| step appears (UTC) | size | this project's calls before it |
|---|---|---|
| 04:00 | +$0.03 | SV1 forward-only (2026-12-13 23:42, $0.015) and DM1 forward-only (01:56, $0.015) |
| 10:00 | +$0.47 | Cepheus, 4 inputs × 100 shots (ended 07:27) |
| 23:00 | +$4.72 | Cepheus, 52 inputs × 200 shots (ended 18:41) |

With a fee per circuit the last two steps would have been $1.37 and $20.02.

What this is and is not: the series is AWS's own estimate of the charges, per
service, not per device and not per task, so each step is matched to a call by
its size and its time. The steps equal the estimates to the cent. The invoice
for December had not been issued when this was read.
