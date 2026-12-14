# DM1 — Amazon Braket on-demand density-matrix simulator

One paid call so far (2026-12-14): a forward-only pass with a gate-noise model
injected. Read `sv1.md` first for the cloud-simulator cost model and
`local-sims.md` (2026-12-14 update) for where the noise option and its
probabilities come from.

## Setup

- Same account, region, bucket and pre-flight as SV1 (`aws-setup.md`). DM1 is
  reached through `braket.aws.qubit` with the DM1 ARN; the runner name is `dm1`.
- Price: $0.075 per minute with a 3 s minimum per task, the same as SV1.
- Stack: `pennylane==0.45.1`, `amazon-braket-pennylane-plugin==1.35.2`,
  `amazon-braket-sdk==1.127.3.post0`, Python 3.13.
- Noise is passed as a Braket `NoiseModel` through the plugin's `noise_model=`
  argument. The runner builds it from `--noise-1q` (depolarizing after every
  one-qubit gate) and `--noise-2q` (two-qubit depolarizing after every
  two-qubit gate).

## First paid call — 2026-12-14 — forward-only with injected gate noise

Record: `results/phase2/dm1_forward/2026-12-14T01-56-51+00-00_dm1_parity.json`
(schema v5, `run_mode=forward_only`, `experiment_group=phase2-dm1-forward`,
`noise_model={depolarizing_1q: 0.0051, depolarizing_2q: 0.0179}`). Reproduce
with:

```powershell
$env:QMLSURVEY_S3_BUCKET = "amazon-braket-qmlsurvey-<account-id>"
python -m qmlsurvey.runner --backend dm1 --task parity --shots 100 `
    --forward-only --n-test-subset 4 --noise-1q 0.0051 --noise-2q 0.0179 `
    --max-cost-usd 0.02 `
    --experiment-group phase2-dm1-forward --out-dir results/phase2/dm1_forward
```

Device snapshot at submit: DM1 `ONLINE`, `is_available=True`, queue 0/0.
`doctor` passed with the S3 probe, and the identical command on
`braket.local.qubit` (local density-matrix simulator) executed 4 tasks
beforehand.

What ran: the weights were trained for 30 epochs on analytic `default.qubit`
(parity reference config, seed 0; final loss 0.0301, test accuracy 1.000),
then the **first 4 test inputs** were evaluated on DM1 at shots=100 with the
noise model above. The two probabilities come from Cepheus's published median
fidelities on 2026-12-14 (simultaneous one-qubit RB 0.99663, CZ 0.98570).

### Predicted vs executed vs billed

| quantity | predicted | observed |
|---|---|---|
| device tasks | 4 (one per test input) | **4** (`qml.Tracker`), 4 `COMPLETED` (Braket Tracker) |
| shots | 400 | 400 |
| actual execution duration | — | **0.019 s** total |
| billed execution duration | 12 s (4 × 3 s minimum) | **12.0 s** |
| cost | $0.0150 | **$0.0150** (Braket Tracker), ratio 1.00 |
| wall time, submit → last result | — | 13.7 s (≈ 3.4 s / task, sequential) |

### Device vs analytic

16 ⟨Z⟩ values (4 inputs × 4 qubits) from DM1 next to the analytic, noiseless
`default.qubit` values for the same weights.

| quantity | observed |
|---|---|
| largest absolute difference | 0.312 |
| mean absolute difference | 0.132 |
| difference ÷ that value's shot-noise σ, RMS over the 16 | 3.57 |
| difference ÷ that value's shot-noise σ, largest | 10.2 |
| test accuracy, DM1 / analytic | 1.000 / 1.000 |
| predictions that agree | 4 of 4 |

σ is `sqrt((1 − ⟨Z⟩²) / 100)` from the analytic value. SV1 without noise gave
an RMS of 0.99 on the same 4 inputs (`sv1.md`). The largest ratio is on a value
whose analytic ⟨Z⟩ is 0.952: its σ is only 0.03, and DM1 returned 0.64.

### DM1 vs the local density-matrix simulator with the same noise

To separate "DM1 applied the model" from sampling error, the same command was
run on the local density-matrix simulator at 100,000 shots, which gives the
noisy expectation values to about ±0.003.

| quantity | observed |
|---|---|
| (DM1 − local) ÷ σ at 100 shots, RMS over the 16 values | 0.70 |
| (DM1 − local) ÷ σ, mean / largest | −0.12 / 1.20 |
| largest absolute difference, DM1 − local | 0.101 |
| noisy ÷ analytic, mean over the 7 values with \|analytic\| > 0.5 | local 0.757, DM1 0.751 |
| largest shift from the noise alone (local − analytic) | 0.244 |

### Findings

1. **DM1 accepts the noise model through the plugin and applies it.** Its
   100-shot values sit within sampling error of the local density-matrix
   simulator running the same model (RMS 0.70 in σ units, none beyond 1.2),
   and well away from the noiseless values (RMS 3.57).
2. **The task and cost model is the same as SV1.** One task per test input,
   each billed at the 3 s minimum: 4 predicted, 4 completed, $0.0150 estimated,
   $0.0150 on the Braket Tracker. 0.019 s of compute was billed as 12 s.
3. **Gate noise at Cepheus's median fidelities shrinks large ⟨Z⟩ values by
   about a quarter** on this 36-gate circuit (ratio 0.75), a shift of up to
   0.24. All 4 predictions survive it.
4. **This is gate noise only.** Readout error cannot be injected through the
   plugin: it applies the noise model before it attaches the observables, so
   the readout term is dropped without a warning (`local-sims.md`). The model
   also acts on the circuit as written, not on the native-gate circuit a QPU
   compiles it to. The numbers above are therefore a floor on what a device
   with these fidelities would do.
5. **Wall time is submit/poll bound**, 3.4 s per task, as on SV1.

What this does *not* say: anything about accuracy (4 inputs), or how close
this noise model is to a real device. The Cepheus forward pass on the same 4
inputs is the comparison: it came back at 5.50 shot-noise σ RMS from the
noiseless values, against 3.57 here (`rigetti_cepheus.md`).

## Spend

- 2026-12-14 forward-only call with injected noise: **$0.0150**.
- Phase-2 cumulative (SV1 + DM1): **$0.4875** of the $1.00 cap.
