# Rigetti Cepheus-1-108Q — first QPU call

One paid call so far (2026-12-14): a forward-only pass over 4 parity test
inputs at 100 shots each. It was made to learn how a QPU batch is submitted
and charged, not to measure accuracy. Read `sv1.md` for the forward-only mode
and `dm1.md` for the gate-noise prediction this is compared against.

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
| cost on the AWS bill | — | not read yet |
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
2. **The charge is $0.47 by AWS's documented price, and the bill has not been
   read.** One task fee plus 400 shots, which is also what the SDK Tracker
   reports. From schema v6 the runner prices a forward-only QPU batch that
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
   details file.

What this does *not* say: anything about accuracy (4 inputs, 3 distinct
circuits), or about this device in general (one task, one qubit placement,
one calibration cycle, 100 shots per input).

## Spend

- 2026-12-14 forward-only call: **$0.47** (one task fee plus 400 shots; the
  Braket SDK Tracker and AWS's documented program-set price agree; the bill
  has not been read).
- Phase-3 cumulative: **$0.47** of the $5.00 cap.
