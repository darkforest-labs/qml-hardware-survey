# Training on a QPU — one gradient, measured on two devices

Roadmap Phase 4 asked whether the hybrid model can train against a QPU at
all. Training it there is out of reach: one epoch on the parity training set
is about 12,000 circuit executions (README, "Cost reality"). So the question
was narrowed to the part of training that touches the device: **does one
parameter-shift gradient taken on a QPU point the same way as the exact
gradient?**

On 2026-12-22 that gradient was taken once on Rigetti Cepheus and once on IQM
Garnet.

In short: yes on both. Over all 54 trainable parameters the cosine between
the hardware gradient and the exact one is 0.955 on Cepheus and 0.991 on
Garnet, and every large entry has the right sign on both. Garnet's gradient
cannot be told apart from one taken on a noiseless simulator at the same 200
shots. Cepheus's is visibly worse than that, and its gradient with respect
to the circuit's own weights is the weakest part (cosine 0.79). Both
gradients are shorter than the exact one, by about the factor the forward
pass shrinks. The roadmap expected the gradient to be buried in shot noise;
at this size it is not. The two gradients cost $5.45 and $17.13.

## What was measured

- The model is the reference one (4 qubits, 2 layers, 54 trainable
  parameters) at its **initial weights** for seed 0: the first step of
  training, where the loss is 0.696. These are the same initial weights every
  seed-0 record in this repository starts from (`init_params_sha256`).
- The input is the first parity training input, bits 0001, label 1.
- One gradient is one forward circuit and, for each of the 28 circuit angles
  (4 encoding angles and 24 circuit weights), two shifted circuits: **57
  circuits**, each at 200 shots.
- It goes through the same model and the same PennyLane and PyTorch path as
  training: `loss.backward()` on a model whose device is the QPU. The plugin
  sends the forward circuit as one program-set task and the 56 shifted
  circuits as another.

The loss gradient has three parts, and the device enters them differently:

| part | entries | share of the exact gradient's squared length | depends on the device through |
|---|---|---|---|
| decoder (classical, after the circuit) | 10 | 63 % | the forward circuit only |
| encoder (classical, before the circuit) | 20 | 33 % | forward and shifted circuits |
| circuit weights | 24 | 4 % | forward and shifted circuits |

So the cosine over all 54 entries is dominated by the decoder, which needs
only four expectation values. The circuit weights are a small part of the
gradient's length and the part that tests the device hardest. Both are
reported throughout.

Tool: `python -m qmlsurvey.gradient` (`src/qmlsurvey/gradient.py`). Records:
`results/phase4/gradient/*.gradient.json`, each with a `.gradient.tasks.json`
file holding the raw counts of all 57 circuits. Reproduce with:

```powershell
$env:QMLSURVEY_S3_BUCKET = "amazon-braket-qmlsurvey-<account-id>"
python -m qmlsurvey.gradient --backend rigetti_cepheus --task parity --shots 200 `
    --max-cost-usd 5.50 --experiment-group phase4-gradient --out-dir results/phase4/gradient
python -m qmlsurvey.gradient --backend iqm_garnet --task parity --shots 200 `
    --max-cost-usd 17.20 --experiment-group phase4-gradient --out-dir results/phase4/gradient

# afterwards, read-only: save the raw counts of both tasks, then check and analyse offline
python scripts/fetch_task_details.py --backend <backend> --record <record>.gradient.json `
    --manifest <the receipt the run printed> --all-tasks
python scripts/analyse_gradient.py <record>.gradient.json

# free: the same gradient on a simulator, with or without injected noise
python -m qmlsurvey.gradient --backend default.qubit --task parity --shots 200
```

Before submitting: both devices were `ONLINE`, in their windows, with empty
queues, and nothing was waiting on the account. The identical command on
`braket.local.qubit` executed 57 circuits in 2 batches. Each call had been
rehearsed against the real device object with every AWS write refused and
the circuits run locally instead: two `run` calls each, one program set of 1
circuit and one of 56.

## Predicted vs submitted vs charged

| quantity | predicted | Cepheus | Garnet |
|---|---|---|---|
| Braket tasks | 2 program-set tasks | **2** (1 and 56 executables) | **2** (1 and 56 executables) |
| shots | 11,400 | 11,400 requested and successful | 11,400 requested and successful |
| cost, estimate | $5.445 and $17.13 | | |
| cost, Braket SDK Tracker | | **$5.445** | **$17.13** |
| if sent as 57 separate tasks | $21.95 and $33.63 | | |
| charge in AWS's billing estimate | | confirmed as part of the day's total (see Spend) | confirmed as part of the day's total (see Spend) |
| first task created → last ended, as the caller saw it | — | 17.7 s | 32.2 s |
| each task created → ended, AWS's timestamps | — | 4.7 s and 5.9 s | 4.6 s and 7.3 s |

The estimate is new code: a gradient is priced as two tasks when the device
advertises program sets that both batches fit, and the run is refused before
submission if the installed plugin would not bundle them.

## The gradients

The middle column is the same gradient taken 20 times on `default.qubit` at
200 shots with no device noise: what sampling alone does. It is stored in
each record. Figures in brackets are the smallest and largest of the 20.

| quantity | exact | shot noise alone | Cepheus | Garnet |
|---|---|---|---|---|
| loss at this input | 0.696 | | 0.672 | 0.677 |
| cosine with the exact gradient, all 54 entries | 1 | 0.991 (0.979–0.997) | **0.955** | **0.991** |
| — circuit weights, 24 entries | 1 | 0.967 (0.935–0.983) | **0.792** | **0.938** |
| — encoder, 20 entries | 1 | 0.990 (0.968–0.999) | 0.972 | 0.994 |
| — decoder, 10 entries | 1 | 0.995 (0.981–0.999) | 0.992 | 0.997 |
| length ÷ exact length, all entries | 1 | 1.01 (0.93–1.16) | 0.825 | 0.897 |
| — circuit weights | 1 | 1.03 (0.94–1.13) | 0.533 | 0.767 |
| — encoder | 1 | 1.00 (0.91–1.12) | 0.550 | 0.803 |
| — decoder | 1 | 1.01 (0.93–1.18) | 0.949 | 0.949 |
| large entries with the right sign (15) | 15 | 15 in every sample | 15 | 15 |
| largest difference in one entry | 0 | | 0.156 | 0.060 |

Reading it:

- **Garnet's gradient is inside the shot-noise range on every direction
  measure.** Eight of the 20 noiseless samples have a lower cosine than
  Garnet's 0.991. What gives it away is its length: the circuit-weight and
  encoder parts are 0.77 and 0.80 of the exact ones, below anything sampling
  produced (0.91 and up).
- **Cepheus's gradient is outside the shot-noise range.** All 20 noiseless
  samples have a higher cosine than its 0.955. The circuit weights are where
  it shows most: cosine 0.79 against a noiseless range of 0.94 to 0.98, and
  about half the exact length.
- **The decoder part is nearly untouched on both** (cosine 0.99, length
  0.95). It depends on four expectation values, which at this input are
  small (|⟨Z⟩| ≤ 0.32), where a multiplicative shrink costs little.
- The two devices' gradients agree with each other about as well as either
  agrees with the exact one: cosine 0.971 between them.

A gradient that points the right way but is shorter is, for plain gradient
descent, a smaller step in the right direction. Adam, which the runner uses,
rescales each entry by its recent magnitude, so a uniform shortening would
largely wash out; the parts being shortened by different factors would not.

## Where the error is: the Jacobian

The record holds the loss gradient. The raw counts next to it also give the
circuit's Jacobian, the derivative of each of the 4 expectation values with
respect to each of the 28 circuit angles: (shifted up − shifted down) / 2.
`scripts/analyse_gradient.py` rebuilds it, and from it the loss gradient by
hand; that rebuilt gradient equals the recorded one, to rounding, for both devices
(`tests/test_gradient_analysis.py`).

| quantity, 4 × 28 Jacobian | Cepheus | Garnet |
|---|---|---|
| cosine with the exact Jacobian | 0.877 | 0.959 |
| length ÷ exact length | 0.647 | 0.832 |
| — columns of the 4 encoding angles: cosine, length | 0.958, 0.625 | 0.991, 0.857 |
| — columns of the 24 circuit weights: cosine, length | 0.823, 0.662 | 0.936, 0.814 |
| RMS difference per entry | 0.112 | 0.065 |
| the same, as a multiple of the most shot noise can give (0.050) | 2.2 | 1.3 |
| forward ⟨Z⟩, device (exact: −0.286, 0.198, −0.319, 0.251) | −0.27, 0.18, −0.18, 0.28 | −0.26, 0.15, −0.24, 0.24 |

**The derivatives shrink by about the same factor as the values.** The
forward passes of Phase 3 kept 0.57 of the ideal expectation values on
Cepheus and 0.83 on Garnet; the Jacobians here keep 0.65 and 0.83 of their
length. That is what noise acting like a contraction of the circuit's output
would do, and it means the forward-pass shrink, which is cheap to measure,
is a usable first estimate of how much gradient signal a device keeps.

## Predicted vs measured

Before the hardware calls the two gradients were predicted on the local
density-matrix simulator: depolarizing noise after every gate of the
submitted circuit, with one overall strength per device, chosen so that the
simulated forward pass shrinks by what Phase 3 measured on that device (0.567
and 0.833). Nothing from the gradient calls went into it. Twenty gradients
were simulated per device; brackets are the smallest and largest.

| quantity | Cepheus predicted | Cepheus measured | Garnet predicted | Garnet measured |
|---|---|---|---|---|
| cosine, all 54 entries | 0.955 (0.931–0.977) | 0.955 | 0.987 (0.962–0.993) | 0.991 |
| cosine, circuit weights | 0.895 (0.837–0.947) | **0.792** | 0.957 (0.929–0.980) | 0.938 |
| cosine, encoder | 0.971 (0.884–0.998) | 0.972 | 0.990 (0.976–0.999) | 0.994 |
| cosine, decoder | 0.978 (0.918–0.997) | 0.992 | 0.990 (0.956–0.999) | 0.997 |
| length ÷ exact, all entries | 0.805 (0.754–0.853) | 0.825 | 0.940 (0.829–1.026) | 0.897 |
| length ÷ exact, circuit weights | 0.606 (0.492–0.716) | 0.533 | 0.873 (0.746–1.037) | 0.767 |

Eleven of the twelve measured figures fall inside the predicted range. The
one that does not is Cepheus's circuit-weight cosine, 0.79 against a
predicted 0.84 to 0.95. In the model that cosine falls to about 0.89 mainly
because a shortened signal sits in the same shot noise; the device turned
the circuit-weight part further than that. Phase 3 found the same device departing from uniform noise in its
first call (`rigetti_cepheus.md`), on other qubits.

The Cepheus prediction was first made on 2026-12-19 with scratch code
(cosine 0.95 over all entries, 0.89 over the circuit weights, length 0.80);
the table's figures are a re-run through the committed module. That re-run
finished after the Cepheus result was back; it reads nothing from any
hardware record. The Garnet prediction finished before the Garnet call was
submitted. The
prediction script itself was scratch code and is not in the repository; the
noise levels are in the table below and one such gradient is one command.

| device | depolarizing, one-qubit gates | depolarizing, two-qubit gates | forward shrink it reproduces |
|---|---|---|---|
| Cepheus | 0.0104 | 0.0366 | 0.567 |
| Garnet | 0.0034 | 0.0119 | 0.833 |

```powershell
python -m qmlsurvey.gradient --backend braket.local.qubit --task parity --shots 200 `
    --noise-1q 0.0034 --noise-2q 0.0119
```

## What the devices ran

| | Cepheus | Garnet |
|---|---|---|
| physical qubits of wires 0–3 | 94, 95, 104, 103 | 14, 9, 10, 15 |
| native gates per circuit | 56 `rx`, 76 `rz`, 8 `cz` | 69 `prx`, 8 `cz` |
| compiled program the same for all 57 circuits | yes | yes |
| calibration published | 06:32 UTC, two minutes before | 02:39 UTC, four hours before |
| simultaneous 1q RB fidelity of the four qubits | 0.9976–0.9983 | 0.9994–0.9997 |
| readout fidelity | 0.972–0.990 | 0.987–0.991 |
| `cz` fidelity of the four pairs | 0.9938–0.9958 | 0.9909–0.9979 |

Cepheus placed the circuit on a third set of qubits, different from both
Phase 3 calls. Garnet used the same four as in Phase 3. By the published
two-qubit fidelities the two placements look alike, and Garnet's one-qubit
fidelities are several times closer to 1.

## Spend

| date | call | Braket SDK Tracker | AWS billing estimate |
|---|---|---|---|
| 2026-12-22 | Cepheus, 57 circuits × 200 shots, two tasks | $5.445 | in the day's total, below |
| 2026-12-22 | Garnet, 57 circuits × 200 shots, two tasks | $17.13 | in the day's total, below |
| | **Phase 4 total** | **$22.575** | |

Project total by the SDK tracker: $44.51 of the $45 cap. No further paid
call is planned.

AWS's billing estimate was read on 2026-12-23 (`rigetti_cepheus.md`, Spend,
describes how to read it for free). The account's Braket series was
unchanged up to its 09:25 UTC reading on 2026-12-22 and **$38.84** higher at
the next one, 15:25 UTC. The four paid calls of that day, the two gradients here
and the two forward passes of `iqm_garnet.md`, sum to **$38.835** by the SDK
tracker ($0.88 + $15.38 + $5.445 + $17.13), and their six tasks are the only
Braket tasks created in the account that day. So the day's charges agree
with the tracker to the cent as a total. The estimate posted once across all
four, so it does not confirm each charge separately.

## Findings

1. **A hardware gradient points the right way.** Cosine with the exact
   gradient 0.955 (Cepheus) and 0.991 (Garnet) over all 54 parameters; all 15
   large entries have the right sign on both.
2. **Shot noise is not what limits it.** The roadmap expected the gradient to
   be dominated by shot noise. At 200 shots and this size sampling alone
   leaves a cosine of 0.99. Garnet matches that; Cepheus is below it because
   of device noise, not sampling.
3. **Device noise shortens the gradient more than it turns it.** Lengths are
   0.83 and 0.90 of exact overall, and 0.53 and 0.77 for the circuit weights.
4. **The derivatives shrink like the values.** The Jacobian keeps 0.65 and
   0.83 of its length where the forward pass kept 0.57 and 0.83.
5. **A noise model fitted to the forward pass alone predicted the gradient.**
   Eleven of twelve figures inside the predicted range; the exception is
   Cepheus's circuit weights.
6. **The circuit weights are the weak part and a small part.** They are 4 %
   of this gradient's squared length. A model whose trainable parameters
   were mostly in the circuit would see cosines nearer 0.79 and 0.94 than
   0.955 and 0.991.
7. **One gradient is two tasks and the estimate was exact** on both devices.
8. **Turnaround was seconds**: 18 s and 32 s for both tasks, with empty
   queues.
9. **The recorded gradient is reproducible from the raw counts** by hand,
   without PennyLane's differentiation, for both devices.

## What this does not say

- That the model trains on either device. This is one gradient, at one set of
  weights, for one input, taken once per device. No optimizer step was taken
  on hardware and no second gradient was measured.
- How the gradient behaves later in training. At the trained weights the
  noise-model prediction is different in kind: at Cepheus's noise level the
  direction stays good but the simulated gradient is 2.7 times too long,
  because shrunken outputs raise the loss. That was not measured on hardware.
- Anything about larger circuits. Four qubits and eight two-qubit gates is
  where noise is mild; the gradient signal a device keeps falls with depth.
- Which device is better in general. Each was measured on one day on four
  qubits.
- Each charge on its own. AWS's billing estimate confirms the day's four
  calls as one total ($38.84 against $38.835 by the tracker), not one by one.

## What an epoch would cost

Not measured, extrapolated from the program-set price: one epoch on the full
parity training set is 11,936 circuit executions at 200 shots, about $1,050
on Cepheus and about $3,500 on Garnet, most of it shots. Thirty epochs, the
reference run, would be about $31,000 and $104,000. How the plugin splits a
batch larger than one program set has not been seen billed. This is why the
phase stops at one gradient.
