# Local simulators — integration notes

Captures friction encountered while running the reference config across the
three local simulators currently wired into `qmlsurvey`. These are
descriptions of what was observed, not interpretations.

## Update — 2026-12-13: shots move from the device to the QNode

Follow-up to item 5 of the 2026-10-03 refresh below. Same stack as that
refresh; also run on Python 3.10 with `pennylane==0.42.3`,
`amazon-braket-pennylane-plugin==1.33.7`, `amazon-braket-sdk==1.110.1`.

1. **`default.qubit` and `lightning.qubit` no longer get `shots=`.**
   `backends.get_device` creates them without shots and records the request on
   the returned device; `HybridModel` reads it back with
   `backends.requested_shots` and applies `qml.set_shots` to its QNode. The
   deprecation warning is gone for both, on 0.45.1 and 0.42.3 (`qml.set_shots`
   exists in 0.42.3). Callers are unchanged: `get_device(backend, wires, shots)`
   followed by `HybridModel(device=...)`.
2. **The shots still reach every execution.** `qml.Tracker` on a 3-input
   forward at shots=200 counts 3 executions / 600 shots, and one training step
   counts 171 executions / 34,200 shots (= `3 × (1 + 2 × 28)` × 200), identical
   on `default.qubit`, `lightning.qubit` and `braket.local.qubit` and on both
   PennyLane versions. `tests/test_finite_shots.py` pins the forward count,
   because the failure to avoid here is an analytic run recorded as a
   finite-shot one.
3. **Braket devices keep `shots=` in the constructor, and keep the warning.**
   The plugin (1.35.2) takes `shots` as its own constructor argument and fixes
   its supported observables and its program-set support from that value at
   construction (`braket_device.py`, `__init__`). Creating the device without
   shots and overriding on the QNode would change that init-time state on the
   paid path, which cannot be re-tested without spending. So the
   `braket.local.qubit` and `braket.aws.qubit` devices are constructed exactly
   as in the billed SV1 runs. Their QNode now also carries the same shot count,
   which the facade treats as a no-op when it equals the device's. PennyLane's
   legacy-device facade still emits the deprecation warning for them on 0.45.1;
   that one needs a plugin release, not a change here.
4. **CI now installs the `braket` extra**, so the `braket.local.qubit` training
   test runs on every push instead of only on a machine that has the plugin.
5. **Newest installable stack checked, not adopted.** In a throwaway Python
   3.13 environment with `amazon-braket-pennylane-plugin==1.36.1.post0`,
   `amazon-braket-sdk==1.128.2`, `amazon-braket-default-simulator==1.43.2`,
   `torch==2.15.0`, `numpy==2.5.5`, `scikit-learn==1.10.0` (PennyLane is still
   0.45.1, the latest): all 24 tests pass, the three Phase-0 reference runs
   reproduce the committed accuracy and loss fields to 1e-6, and the execution
   and shot counts in item 2 are the same.
6. **Plugin 1.36 is a different kind of device.** `qml.device("braket.local.qubit")`
   returns PennyLane's `LegacyDeviceFacade` around the plugin's device on
   1.35.2, and a `BraketLocalQubitDevice` that subclasses PennyLane's `Device`
   directly on 1.36.1.post0. The local counts above did not change, but the
   SV1 runs billed since October were made on 1.35.2 (the June call on
   1.33.7, `sv1.md`) and nothing has been billed on 1.36.
   `pyproject.toml` only sets a floor (`>=1.30`), so a fresh install on
   Python 3.11 or later gets 1.36 (CI did on 3.11–3.13; Python 3.10 resolves
   to 1.33.7). Before a paid call, check which one is installed.
7. **Forward-only mode, local check.** `--forward-only` trains on analytic
   `default.qubit` and runs only the test split on the target. On
   `braket.local.qubit` at shots=200, parity, 30 reference epochs: 52 inputs,
   52 executions (estimate 52), 2.2 s. Test accuracy 1.000 on the device and
   on the analytic reference, predictions agree on all 52 inputs. The largest
   difference between a sampled ⟨Z⟩ and its analytic value is 0.167 over the
   208 values, against a per-value shot-noise standard deviation of at most
   0.071; that is the size shot noise alone produces on a noiseless simulator.
   The weights sent to the target are those of a plain `default.qubit` run
   with the same seed (same init hash and training loss; pinned by
   `tests/test_forward_only.py`).
8. **Thread pools, not the simulators, were taking the machine.** On a 14-core
   / 20-thread desktop torch starts 14 threads and OpenBLAS 20. Average busy
   cores (process CPU time / wall time) for five workloads, capped at 2
   threads and at the library defaults:

   | Workload | 2 threads: wall, cores | defaults: wall, cores |
   |---|---|---|
   | `default.qubit` parity, 30 epochs, analytic | 3.1 s, 1.2 | 3.7 s, 7.6 |
   | `default.qubit` mnist_pca, 30 epochs, analytic | 12.9 s, 1.1 | 13.5 s, 2.5 |
   | `lightning.qubit` parity, 5 epochs, analytic | 7.4 s, 1.4 | 8.6 s, 6.4 |
   | `braket.local.qubit` forward-only, 52 inputs | 3.7 s, 1.2 | 4.4 s, 6.5 |
   | `default.qubit` 12 qubits × 8 layers, 6 gradients | 1.7 s, 2.0 | 2.2 s, 13.9 |

   One run each, with another job holding about 13 logical cores at the time
   and the capped run made first, so the wall times are indicative only. The
   core counts are the finding: the defaults burn 2 to 14 cores for no gain at
   this circuit size. `qmlsurvey.max_workers()` now caps torch, OpenMP and
   BLAS at 4 threads unless `QMLSURVEY_MAX_WORKERS` says otherwise, and each
   record stores the cap under `hardware`. The Braket local simulator's
   process pool is not involved: the plugin runs a batch sequentially unless
   the device is created with `parallel=True`.

## Update — 2026-12-14: injected noise on the local density-matrix simulator

`get_device(..., noise=...)` and the runner's `--noise-1q` / `--noise-2q`
build a Braket `NoiseModel`: depolarizing after every one-qubit gate and
two-qubit depolarizing after every two-qubit gate. `braket.local.qubit` then
runs on the SDK's local density-matrix simulator (`backend="braket_dm"`);
`dm1` accepts the same model. Any other backend refuses it. Stack as in the
2026-12-13 update; the tests also pass on plugin 1.33.7 and 1.36.1.post0.

1. **Readout noise cannot be injected through the plugin, and the failure is
   silent.** A Braket readout noise (`Noise.BitFlip` with `ObservableCriteria`)
   is attached to the observables of a circuit. The plugin applies the noise
   model while it converts the gates and adds the observables afterwards, so
   the readout term finds nothing to act on. No error, no warning. Evidence,
   identical on plugin 1.33.7, 1.35.2 and 1.36.1.post0: `NoiseModel.apply` on
   a Braket circuit that already has an observable yields
   `{Ry: 2, Depolarizing: 2, BitFlip: 1}`; the circuit the plugin runs for the
   same model is `{Ry: 2, Depolarizing: 2}`; and ⟨Z⟩ of |0⟩ with a 0.25 readout
   bit flip requested comes back 0.987, not 0.49. The option here therefore
   has no readout term, and an unknown noise key is an error.
2. **The gate noise is applied as intended.** For the reference circuit the
   simulator runs 12 `Ry`, 16 `Rz` and 8 `CNot` (each `Rot` becomes
   `Rz Ry Rz`), with 28 `Depolarizing` and 8 `TwoQubitDepolarizing` channels,
   one after each gate.
3. **Probabilities taken from Cepheus's own published calibration.** Live
   `properties.standardized` on 2026-12-14 00:02 UTC, medians over 107 qubits
   and 193 pairs: simultaneous one-qubit RB fidelity 0.99663, CZ interleaved
   RB fidelity 0.98570 (isolated one-qubit RB is 0.99828; readout fidelity
   0.968; T1 25 µs, T2 9.5 µs). Converted with `p = 3/2 (1 − F)` for
   one-qubit depolarizing and `p = 5/4 (1 − F)` for two-qubit depolarizing:
   **0.0051 and 0.0179**.
4. **What that model does to the parity forward pass** (weights from 30
   analytic epochs, all 52 test inputs, forward-only, one run each):

   | run | shots | largest ⟨Z⟩ difference | difference ÷ σ, RMS | test acc | predictions agreeing |
   |---|---|---|---|---|---|
   | no noise (control) | 100 | 0.200 | 0.92 | 1.000 | 52 / 52 |
   | Cepheus-median gate noise | 100 | 0.406 | 3.57 | 1.000 | 52 / 52 |
   | Cepheus-median gate noise | 5000 | 0.257 | 24.2 | 1.000 | 52 / 52 |

   The control sits near 1, as it should. With gate noise the RMS at 100
   shots is about 3.6: values near ±1 have the smallest sampling error, so a
   modest shrink shows up as many σ. The 5000-shot row shows the bias itself,
   up to 0.26 in ⟨Z⟩. The classification survives in all three.
5. **This is a floor, not a forecast, for the QPU.** The model has no readout
   error (the published median would shrink every ⟨Z⟩ by a further factor of
   about 0.94), acts on the circuit as written rather than on the longer
   `rx` / `rz` / `cz` circuit Cepheus compiles it to, and has no crosstalk or
   decoherence. A Cepheus forward pass at 100 shots that came back with an RMS
   near 1 would be more surprising than one well above 4.
6. **`dm1` was called with this model later the same day** (first 4 test
   inputs, 100 shots, 4 tasks, $0.015). Its values agree with this local
   simulator within sampling error; see `dm1.md`.

## Update — 2026-12-14: the three `braket.local.qubit` cells of the cross-simulator matrix

The matrix below had been 6 of 9 since June: the `braket.local.qubit` cells
were blocked by PL #4462 until 2026-10-03 and not run after that because of
their length. They are now recorded in `results/phase1/cross_sim/` (schema
v5, clean tree). Reference config, seed 0, shots=1000, parameter-shift
gradients, same stack as the 2026-12-13 update.

They were run as three processes at once, one per task, each on one thread
(`QMLSURVEY_MAX_WORKERS=1`) at below-normal priority, by calling `run()` with
the arguments `scripts/run_phase1_matrix.py` uses for this backend. The
script has since gained `--backends` / `--tasks`, so the same cells are now
`python scripts/run_phase1_matrix.py --backends braket.local.qubit`.

| task | executions predicted | executed | wall time | per execution | test acc (analytic) | final loss (analytic) |
|---|---|---|---|---|---|---|
| parity | 356,572 | 356,572 | 147 min | 24.7 ms | 1.000 (1.000) | 0.0351 (0.0301) |
| moons | 419,460 | 419,460 | 165 min | 23.6 ms | 0.883 (0.900) | 0.2165 (0.2204) |
| mnist_pca | 559,280 | 559,280 | 203 min | 21.8 ms | 1.000 (1.000) | 0.0490 (0.0479) |

"Analytic" is the `default.qubit` cell for the same task.

1. **The execution count is exact at full scale.** `catalog.estimate_task_count`
   matched `qml.Tracker` to the unit on all three: 1,335,312 circuit executions
   and 1.34 × 10⁹ shots in total. Until now it had been checked on runs of at
   most 23,820 executions.
2. **Finite-shot, parameter-shift training lands where analytic backprop
   does.** All three start from the same initial weights as the analytic cells
   (same `init_params_sha256`). Parity and mnist_pca reach the same test
   accuracy. Moons classifies 53 of 60 test inputs correctly against 54, with
   the same best-epoch accuracy (0.933) and the same final training accuracy
   (0.929). Final losses differ in the third decimal. One run each.
3. **It takes hours where the analytic simulators take seconds.** 147 to 203
   minutes against 1.2 s on `default.qubit`, a factor of about 7,000 to
   10,000. The cost is the number of executions (one per input and shifted
   parameter), not the simulator: 22 to 25 ms each here, about 20 ms in a
   120-execution check run alone on the same machine, 15 ms at shots=200 on
   2026-10-03.
4. **This is the local picture of the SV1 number.** The same 356,572
   executions on SV1 are 356,572 billed tasks, about $1,337 for parity (cost
   table in the README). Locally they are free and take two and a half hours.

## Refresh — 2026-10-03

Stack moved to Python 3.13 with `pennylane==0.45.1`,
`pennylane-lightning==0.45.0`, `torch==2.14.1`, `numpy==2.5.3`,
`amazon-braket-sdk==1.127.3.post0`, `amazon-braket-pennylane-plugin==1.35.2`.
The June note's "package index frozen at 0.42.3" was the Python 3.10 ceiling:
PennyLane 0.42.3 is the last release for 3.10.

1. **PL #4462 is still open at 0.45.1.** The unchanged `HybridModel` raises the
   same `NotImplementedError` on `braket.local.qubit` (shots=200) *and* on
   `default.qubit` with shots=200. Analytic `default.qubit` is unaffected.
2. **`qml.transforms.broadcast_expand` sidesteps it.** Wrapping the QNode so the
   batch is split into one tape per input before execution makes
   `loss.backward()` succeed on both devices, with non-zero gradients on the
   encoder and the quantum weights. `HybridModel` now applies it whenever the
   device has finite shots (`model.broadcast_expanded`). Analytic sims keep the
   single broadcasted tape; the Phase-0/1 analytic results are unaffected.
3. **Execution count is exactly predictable.** `qml.Tracker` on one `_train`
   epoch with 8 train / 4 test inputs counted 456 executions for forward +
   parameter-shift backward (= `8 × (1 + 2 × 28)`) plus 12 for the no-grad
   eval pass, on both `default.qubit` and `braket.local.qubit`. A 2-epoch
   parity run (204 / 52) executed 23,820 tapes, matching
   `catalog.estimate_task_count` to the unit. Wall time on
   `braket.local.qubit` at 200 shots: 369 s for those 2 epochs (≈ 15 ms per
   tape), so the 30-epoch reference config would take ≈ 90 min locally.
4. **The June `default.qubit` + shots "probabilities do not sum to 1" error is
   gone.** With the expanded path all four finite-shot `default.qubit` cells
   of the shot-noise sweep now complete (see below; the sweep was re-run).
5. **Deprecation to watch:** PennyLane 0.45 warns that setting `shots` on the
   device is deprecated in favour of a `set_shots` transform on the QNode.
   `backends.get_device` still passes `shots=` to the device; it works, but a
   future release will need the transform.
6. **`qml.specs` output changed shape** (dict → `CircuitSpecs` dataclass with a
   `.resources` object). `runner._circuit_fingerprint` silently recorded
   `num_gates=0, depth=0` until patched to read both shapes. Records written
   between the stack upgrade and the patch would have had an empty fingerprint;
   none were committed.

## Refresh — 2026-06-19

All Phase-1 sweeps were re-run on the current installable stack:
`pennylane==0.42.3`, `pennylane-lightning==0.42.0`, `torch==2.11.0`,
`numpy==2.2.6`, `amazon-braket-sdk==1.110.1`,
`amazon-braket-pennylane-plugin==1.33.7`.

- **Deterministic results reproduced exactly.** Phase-0 reference accuracies,
  the cross-sim accuracy/loss matrix, and the full trainability
  gradient-variance grid are bit-for-bit identical to the 2026-04 run (only
  wall times and timestamps differ). The harness is stable across the ~7-week
  gap on this machine.
- **Both integration blockers reproduce unchanged** on `pennylane==0.42.3`:
  PL #4462 (broadcasted parameter-shift on `braket.local.qubit`) and the
  `default.qubit` + torch + finite-shots `ValueError: probabilities do not
  sum to 1`. See the sections below.
- **The "does a newer PennyLane fix them?" question could not be answered in
  this environment.** Upstream PennyLane has advanced to **0.45.0**
  (released 2026-05-12), but the package index reachable from this host is
  frozen at 0.42.3: `pip` enumerates a maximum of `0.42.3` even against
  `--index-url https://pypi.org/simple`, and refuses `pennylane==0.43.0` /
  `0.45.0` with "No matching distribution found." Retesting #4462 and the
  finite-shots sampler against ≥0.43 is a follow-up that requires a host
  with index access to current PennyLane.
- **One stochastic delta.** The 100-shot `braket.local.qubit` parity cell came
  back `1.0000 ± 0.0000` this run, versus `0.9981 ± 0.0061` in 2026-04. The
  shot-noise script seeds `default.qubit`'s sampler but does not control
  `braket.local.qubit`'s sampler, so that boundary cell varies run-to-run —
  consistent with the original observation that shot noise barely registers
  on this clean-margin task.

## Backends covered

| Backend              | Provider              | Analytic mode | Adjoint diff | Notes |
|----------------------|-----------------------|---------------|--------------|-------|
| `default.qubit`      | PennyLane (built-in)  | Yes (`shots=None`) | Yes | Reference simulator. |
| `lightning.qubit`    | PennyLane (C++ ext.)  | Yes           | Yes          | Faster on large circuits, slower on small. |
| `braket.local.qubit` | Amazon Braket plugin  | No            | No           | Requires `pip install -e .[braket]`; defaults `shots=1000`. |

## Phase-1 cross-simulator matrix (reference config)

`n_qubits=4, n_layers=2, epochs=30, lr=0.05, seed=0`, three tasks
(`parity`, `moons`, `mnist_pca`). Recorded in `results/phase1/cross_sim/`.

| Backend            | Task       | Final test acc | Final loss | Wall time (s) |
|--------------------|------------|---------------:|-----------:|--------------:|
| `default.qubit`    | parity     | 1.0000         | 0.030083   |  1.19 |
| `default.qubit`    | moons      | 0.9000         | 0.220416   |  1.21 |
| `default.qubit`    | mnist_pca  | 1.0000         | 0.047948   |  1.26 |
| `lightning.qubit`  | parity     | 1.0000         | 0.030083   | 33.02 |
| `lightning.qubit`  | moons      | 0.9000         | 0.220416   | 40.46 |
| `lightning.qubit`  | mnist_pca  | 1.0000         | 0.047948   | 54.67 |
| `braket.local.qubit` | parity   | 1.0000         | 0.035080   |  8817.36 |
| `braket.local.qubit` | moons    | 0.8833         | 0.216462   |  9888.71 |
| `braket.local.qubit` | mnist_pca| 1.0000         | 0.048961   | 12191.09 |

The `default.qubit` and `lightning.qubit` rows are analytic with
backpropagation (2026-06-19). The `braket.local.qubit` rows are shots=1000
with parameter-shift gradients (2026-12-14, three runs sharing the machine);
see the 2026-12-14 update above.

### Agreement

`default.qubit` and `lightning.qubit` agree on the reference config to at
least 6 decimal places of final loss for all three tasks (and are bitwise
identical on the metrics PennyLane returns to PyTorch). Treating
`default.qubit` as ground truth, `lightning.qubit` reproduces it.

### Wall-time observation

At `n_qubits=4`, `lightning.qubit` is roughly 28–43× slower than
`default.qubit` end-to-end on the 2026-06-19 run (the 2026-04 run measured
23–33×; the gap is wall-time noise — the accuracies and losses above are
bit-identical across both runs). This is consistent with PennyLane's published
guidance that the C++ backend pays a per-call overhead that only amortizes
on larger circuits; we have not measured the crossover point yet.

## `braket.local.qubit` — broadcasting / parameter-shift block

> **Superseded 2026-10-03.** This section records the block as found in
> April–June 2026. `HybridModel` now applies `qml.transforms.broadcast_expand`
> on finite-shot devices, so training on `braket.local.qubit` works; see
> "Refresh — 2026-10-03" at the top. Of the three options listed below, the
> project took a variant of option 2 (per-input expansion done by a PennyLane
> transform, applied to every finite-shot device rather than one backend).
> Option 3 did not pan out: #4462 is still open at 0.45.1.

All three `braket.local.qubit` runs failed with:

> `NotImplementedError: Computing the gradient of broadcasted tapes with
> respect to the broadcasted parameters using the parameter-shift rule
> gradient transform is currently not supported.` (PennyLane issue #4462.)

`HybridModel.forward` deliberately uses input broadcasting (project hard
rule #4 — no Python `for` over batch). `braket.local.qubit` does not support
adjoint differentiation, so PennyLane falls back to parameter-shift, which
in turn does not support broadcasted parameters in the current versions
(`pennylane==0.42.3`, `amazon-braket-pennylane-plugin==1.33.7`).

This is a real integration constraint surfaced by the survey, not a project
bug. Options if we want `braket.local.qubit` coverage in later phases:

1. **Inference-only path.** Use it for forward / shot-noise characterisation
   on parameters that were already trained on `default.qubit`. The forward
   pass works under broadcasting; only `loss.backward()` blows up.
2. **Per-sample loop, `braket.local.qubit` only.** Would violate the
   broadcasting rule for the rest of the codebase, so worth a separate
   helper rather than bending `HybridModel`.
3. **Wait for upstream.** Track PL #4462; revisit.

For now the matrix is honest about the gap rather than working around it.

## Shot-noise sweep (option 1: inference-only on `braket.local.qubit`)

> **Updated 2026-10-03.** The sweep was re-run on PennyLane 0.45.1. The four
> finite-shot `default.qubit` cells that raised "probabilities do not sum to 1"
> in June now complete (accuracy 1.0 in all 10 trials at every shot count), as
> do all `braket.local.qubit` cells. `results/SUMMARY.md` has the current
> table; the text below describes the June run.

`scripts/run_phase1_shot_noise.py` trains the reference parity model once
on `default.qubit` analytic, then evaluates the trained `state_dict` on the
parity test set at multiple shot counts on each backend that accepts
forward inference (10 independent shot draws per cell). Recorded in
`results/phase1/shot_noise/parity_shot_noise.json`.

| Backend              | Shots   | Mean acc | Std    | Min    | Max    | Notes                  |
|----------------------|---------|---------:|-------:|-------:|-------:|------------------------|
| `default.qubit`      | analytic| 1.0000   | 0.0000 | 1.000  | 1.000  | reference              |
| `default.qubit`      | 5000    | —        | —      | —      | —      | failed (see below)     |
| `default.qubit`      | 1000    | —        | —      | —      | —      | failed                 |
| `default.qubit`      | 500     | —        | —      | —      | —      | failed                 |
| `default.qubit`      | 100     | —        | —      | —      | —      | failed                 |
| `braket.local.qubit` | 5000    | 1.0000   | 0.0000 | 1.000  | 1.000  | option 1 works         |
| `braket.local.qubit` | 1000    | 1.0000   | 0.0000 | 1.000  | 1.000  | option 1 works         |
| `braket.local.qubit` | 500     | 1.0000   | 0.0000 | 1.000  | 1.000  | option 1 works         |
| `braket.local.qubit` | 100     | 1.0000   | 0.0000 | 1.000  | 1.000  | 2026-04 run: 0.9981 ±0.0061 (stochastic) |

Two integration findings:

1. **Option 1 is viable.** `braket.local.qubit` runs forward-only on
   broadcasted batches without hitting PL #4462, because gradients are
   never invoked. The backend is reachable for shot-noise / inference work
   on weights trained elsewhere; what it cannot currently do is train.
2. **`default.qubit` + `interface="torch"` + broadcasting + finite shots
   raises `ValueError: probabilities do not sum to 1`.** The shot sampler
   in `pennylane/devices/qubit/sampling.py::_sample_probs_numpy` enforces
   exact sum-to-one and the torch-side probabilities drift outside that
   tolerance under broadcasting. This is a second real integration block
   surfaced by the survey. The matrix above leaves those cells dashed
   rather than masking the failure.

The parity model used here is small and trains to a clean separation, so
shot noise barely registers even at 100 shots: the 2026-04 run had a single
misclassified test point in one trial out of ten (0.9981); the 2026-06 re-run
had none (1.0000). Either way the cell sits at the boundary of detectability.
Tasks with smaller margins (planned for later phases) should produce more
discriminating shot-noise data.

## Trainability / gradient-variance sweep

`scripts/run_phase1_trainability.py` sweeps a (`n_qubits`, `n_layers`) grid
on `default.qubit` (analytic, backprop). For each cell it draws
`N_INITS = 200` independent random initialisations of `quantum_weights`
from `Uniform[-π, π]` (the canonical barren-plateau prescription),
holding the encoder, decoder, and a fixed batch (`BATCH = 32`) constant
per cell. For each init it does one forward + backward of cross-entropy
loss and records `Var` across inits of every quantum-weight gradient
component. Recorded in `results/phase1/trainability/`.

Mean over parameter components of `Var(∂loss/∂θ)` across the 200 inits:

| `n_qubits` \\ `n_layers` |        1 |        2 |        4 |        8 |
|------------------------:|---------:|---------:|---------:|---------:|
|                       2 | 1.74e-03 | 1.83e-04 | 7.14e-05 | 2.85e-06 |
|                       4 | 1.14e-04 | 6.56e-05 | 1.81e-04 | 3.84e-04 |
|                       6 | 2.88e-05 | 3.24e-05 | 2.28e-05 | 5.65e-05 |
|                       8 | 3.03e-05 | 6.98e-06 | 5.54e-06 | 1.15e-05 |
|                      10 | 1.59e-05 | 1.54e-06 | 1.33e-06 | 1.73e-06 |
|                      12 | 9.49e-06 | 2.29e-06 | 5.08e-07 | 5.86e-07 |

Three integration observations:

1. **Width dominates depth in this circuit.** Holding `n_layers` fixed,
   `grad_var_mean` falls roughly two to three orders of magnitude as
   `n_qubits` goes from 2 → 12 — consistent with the published
   ~`O(2^-n)` barren-plateau scaling for hardware-efficient ansätze with
   Pauli-Z readouts. Holding `n_qubits` fixed, depth has a weaker and
   non-monotonic effect (visible in the `n_qubits=4` row, where 8 layers
   actually has higher variance than 1 layer).
2. **The reference config sits at the top of the usable band.** The
   project's reference cell `(n_qubits=4, n_layers=2)` posts
   `grad_var_mean ≈ 6.6e-05`, three orders of magnitude above the
   `(12, 4)` corner at `5.1e-07`. Anything past `n_qubits ≈ 10` with
   `n_layers ≥ 2` is in territory where vanilla gradient training will
   need either smarter initialisation or a different objective.
3. **Wall time is tractable.** The full 24-cell × 200-init sweep ran in
   5.7 minutes on `default.qubit`; the worst cell `(12, 8)` cost
   ~338 ms / init.

Caveats: this is one circuit family (`HybridModel`'s
`Rot + linear-CNOT-chain` ansatz) on one synthetic batch with one
init distribution. The numbers above describe **this** circuit's
trainability curve, not "barren plateaus in general".

## Reproducing

```powershell
$env:PYTHONNOUSERSITE = "1"  # if a Python 3.13 user-site is on PATH
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev,braket]
python scripts/run_phase1_matrix.py
python scripts/run_phase1_shot_noise.py
python scripts/run_phase1_trainability.py
```
