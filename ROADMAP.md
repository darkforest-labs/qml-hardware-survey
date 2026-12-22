# Roadmap: qml-hardware-survey

This project is a **capability probe / integration survey**, not a research
program. Deliverables are integration notes, run records, and a comparison
table — not claims about quantum advantage. Each phase has a concrete exit
condition and a cost ceiling.

Status legend: `[ ]` not started · `[~]` in progress · `[x]` done · `[-]` skipped

---

## Phase 0 — Foundation (free, local only)

**Goal:** prove the harness end-to-end before spending a cent.

- [x] CI: GitHub Actions running `pytest` + `ruff check` on push (local sims only).
- [x] Add `lightning.qubit` to the smoke-test matrix alongside `default.qubit`.
- [x] Pin `RunRecord` schema with a `schema_version: 1` field; add `tests/test_runrecord_schema.py` round-trip test.
- [x] Capture `pip freeze` (or at least `pennylane`, `torch`, plugin versions) into `RunRecord.environment`. Currently records only Python + platform.
- [x] Seed audit: confirm `torch.manual_seed` + numpy/sklearn seeds are all controlled per task. Add `test_determinism.py` that runs the same task twice and asserts identical `final_test_acc`.
- [x] Decide on a fixed `(seed, n_qubits, n_layers, epochs, lr)` "reference config" per task and record it in `README.md`. Every cross-backend comparison uses this config.

**Exit:** `pytest -q` green, one reference-config `RunRecord` per task on `default.qubit` committed under `results/phase0/`. **✅ met.**

---

## Phase 1 — Local simulator characterization (free)

**Goal:** know what the model can and cannot do *before* hardware noise enters.

- [x] Run reference config on **all three local sims** (`default.qubit`, `lightning.qubit`, `braket.local.qubit`) × all three tasks = 9 records. Same seed. *(**9/9 done 2026-12-14.** The three `braket.local.qubit` cells, shots=1000 with parameter-shift, executed exactly the predicted 356,572 / 419,460 / 559,280 circuits in 147 / 165 / 203 minutes and reach the analytic cells' test accuracy on parity and mnist_pca and 53 of 60 against 54 on moons. They had been blocked by PL #4462 — broadcasted parameter-shift gradients unsupported — until 2026-10-03, when `broadcast_expand` removed the block (see Phase 2). Documented in `docs/integration-notes/local-sims.md`.)*
- [x] Sanity check: `default.qubit` and `lightning.qubit` should agree to numerical noise; `braket.local.qubit` (with finite shots) should agree within shot-noise CIs. Document any disagreement. *(default.qubit ≡ lightning.qubit to 6 decimals on all three tasks; lightning ≈23–33× slower at 4 qubits; braket gap noted above.)*
- [x] **Shot-noise sweep** on one task (parity is cheapest): shots ∈ {100, 500, 1000, 5000, analytic}. Plot accuracy vs shots. This is the calibration curve we'll need to interpret QPU runs. *(`scripts/run_phase1_shot_noise.py` + option-1 inference path. `braket.local.qubit` reachable for forward-only at all shot counts; parity model saturates accuracy except 1/10 trials at 100 shots. `default.qubit` torch interface + broadcasting + finite shots blocks on `_sample_probs_numpy` "probabilities do not sum to 1" — second integration finding logged in `docs/integration-notes/local-sims.md`.)*
- [x] **Trainability check**: gradient variance vs `n_qubits` ∈ {2, 4, 6, 8, 10, 12} × `n_layers` ∈ {1, 2, 4, 8}, 200 inits/cell on `default.qubit`. Result: `grad_var_mean` falls ~3.5 orders of magnitude across the grid (1.7e-3 → 5.1e-7); width dominates depth; reference `(4, 2)` cell is three orders of magnitude above the `(12, 4)` corner. See `docs/integration-notes/local-sims.md`.
- [x] First rollup: `scripts/rollup.py` ingests `results/**/*.json` and emits `results/SUMMARY.md`. *(Stdlib-only, schema-aware: dispatches on `experiment_group` for phase0-reference, phase1-cross-sim, phase1-shot-noise, phase1-trainability; per-cell trainability files skipped silently; unknown groups surfaced.)*

**Exit:** rollup table shows the three local sims agreeing on the reference config; shot-noise + trainability sweeps documented in `docs/integration-notes/local-sims.md`; `results/SUMMARY.md` regenerable from `python scripts/rollup.py`.

---

## Phase 2 — AWS plumbing dry-run (≤ $1 total)

**Goal:** de-risk every non-quantum failure mode (auth, region, quota, plugin install) on the cheapest possible cloud target.

- [x] Document AWS setup in `docs/integration-notes/aws-setup.md`: account, region enable, S3 results bucket, IAM policy, `aws configure sso` or access keys, Braket service activation. *(Corrected 2026-06: the results bucket name must start with `amazon-braket-`.)*
- [x] Add a `qmlsurvey doctor` subcommand (or `scripts/doctor.py`) that checks: boto3 importable, plugin importable, Braket-visible devices, S3 bucket writable, current AWS region. Run before *any* paid call. *(All checks PASS against a live account; see `aws-setup.md` §8.)*
- [x] **First paid call**: done as a **forward/inference-only** call on `sv1` (2 inputs, shots=100). Billed $0.0075 (2 tasks × 3 s minimum) vs $0.00375 estimated; estimator since fixed to count tasks. See `docs/integration-notes/sv1.md`.
- [x] **Unblock finite-shot training (2026-10-03).** PL #4462 is still open at PennyLane 0.45.1, but wrapping the QNode in `qml.transforms.broadcast_expand` makes `loss.backward()` work on `braket.local.qubit` and finite-shot `default.qubit`. Wired into `HybridModel` for any finite-shot device; `catalog.estimate_task_count` predicts the task fan-out exactly (verified with `qml.Tracker`: 23,820 estimated = 23,820 executed for 2 epochs of parity). Cost consequence: the reference config costs ≈ $1,337 on SV1 (356,572 tasks) — see README "Cost reality".
- [x] ~~One full reference-config run on `sv1` for each of the three tasks.~~ Unaffordable (above). Re-scoped and **done 2026-10-04**: one micro-training run on `sv1` — parity, 2 train / 2 test inputs, 1 epoch via `--n-train-subset 2 --n-test-subset 2`. Predicted 120 tasks / $0.45; Braket Tracker billed 120 tasks / **$0.45** (1.56 s real compute billed as 360 s). First gradient computed through `braket.aws.qubit`. Record under `results/phase2/sv1_micro/`; see `sv1.md`.
- [x] **Forward-only rehearsal on `sv1` (2026-12-13).** The runner's `--forward-only` mode: weights trained on analytic `default.qubit`, first 4 parity test inputs evaluated on SV1 at shots=100. Predicted 4 tasks / $0.015; Braket Tracker billed 4 tasks / **$0.015**. SV1's 16 ⟨Z⟩ values differ from the analytic ones by shot noise only (normalised RMS 0.99). Record under `results/phase2/sv1_forward/`; see `sv1.md`.
- [x] One forward run on `dm1` with a deliberately injected noise model — substrate for predicting what QPUs will do. Inference-only (few tasks). *(2026-12-14: the runner takes `--noise-1q / --noise-2q` (gate depolarizing) on `dm1` and on `braket.local.qubit`, which then uses the local density-matrix simulator. Readout noise cannot be injected this way: the PennyLane plugin drops it silently. Checked locally with probabilities derived from Cepheus's published median fidelities, see `local-sims.md`. **Done 2026-12-14:** first 4 parity test inputs at shots=100 with those probabilities; predicted 4 tasks / $0.015, Braket Tracker billed 4 tasks / **$0.015**. DM1's values match the local density-matrix simulator running the same model within sampling error (RMS 0.70 in shot-noise units) and sit 3.6 shot-noise σ RMS from the noiseless values; 4 of 4 predictions unchanged. See `docs/integration-notes/dm1.md`.)*

**Exit:** `docs/integration-notes/sv1.md` populated with billed-vs-estimated table ✅ (three calls, all reconciled to the cent); `dm1.md` populated ✅ (one call, reconciled to the cent); `doctor` script committed ✅ (now also reports QPU windows / queue). **Phase-2 spend: $0.4875 of the $1.00 cap.** Every Phase-2 item is done. The remaining budget does not cover another training run.

**Hard cap:** $1 cumulative across this phase. If exceeded, stop and inspect the cost model in `catalog.estimate_cost_usd` — its `estimated_runtime_minutes=0.05` default is almost certainly wrong for real workloads.

---

## Phase 3 — First QPU contact (≤ $5 total)

**Goal:** one small, well-characterized run on the cheapest QPU. Inference-only, no training.

- [x] Pick **Rigetti Cepheus-1-108Q** ($0.000425/shot + $0.30/task) — cheapest per-shot (replaced Ankaa-3 on 2026-04-07).
- [x] Workflow: train on `default.qubit` to convergence on parity, then run *forward pass only* on QPU with the trained weights. Compare QPU-Z-expectations to simulator-Z-expectations sample-by-sample. Isolates "circuit fidelity" from "training under noise." *(Done 2026-12-14 for the first 4 test inputs; see the next-but-one item.)*
- [x] Shots: 200. Estimated cost ~$0.39 (200 × $0.000425 + $0.30). Cap: `--max-cost-usd 1.00`. *(2026-10-05: that figure is for **one** input. Each test input is a separate circuit. If Braket program sets bundle them into one task, as the device properties and plugin source indicate, the full 52-input parity test set is ≈ $4.70; if they do not, ≈ $20. Unverified either way.)* *(2026-12-14: the 4-input call below went out as one task, and AWS documents one task fee per program set, so all 52 test inputs cost $2.51 at 100 shots or $4.72 at 200. Added to the $0.47 already spent, the 200-shot version takes the phase to $5.19. The 200-shot version was chosen and approved with that stated; see the cap note below. **Done 2026-12-14:** one program-set task, $4.72 estimated and $4.72 on the SDK Tracker, 4 min 35 s from created to ended. 51 of 52 predictions match the analytic model. ⟨Z⟩ values shrink to 0.567 of ideal against 0.745 predicted from the published calibration, the same as in the 4-input call on different qubits; the calibration model with gate errors doubled comes close. See `docs/integration-notes/rigetti_cepheus.md`.)*
- [x] **Do this first: a 4-input, 100-shot forward pass on Cepheus** to measure the QPU cost model. Billed ≈ $0.47 means program sets bundle (one $0.30 fee); ≈ $1.37 means one fee per circuit. Fits the current cap either way. Run it with the runner's `--forward-only --n-test-subset 4` (added 2026-12-13; exercised on the local simulators and billed once on SV1, see Phase 2). *(2026-12-14: rehearsed offline against the real Cepheus device object with task creation blocked. The plugin builds one program set of 4 executables / 400 shots and makes a single `run` call, so one task is what will be submitted. That settles the task count, not the charge: the SDK's cost tracker computes a QPU task as one fee plus shots, so the $0.47-versus-$1.37 question is answered by the AWS bill a day later, not by the tracker. `qml.Tracker` records nothing on the program-set path, so `device_executions` will be empty in the record.)* **Done 2026-12-14:** submitted as **one program-set task** (4 executables, 400 shots); the SDK Tracker reports **$0.47** against the $1.37 upper bound, which is also AWS's documented price for a program set (one task fee plus shots); AWS's billing estimate, read 2026-12-19, rose by the same $0.47 after the call. The runner now prices a forward-only QPU batch that fits in one program set as one task (schema v6) and keeps the upper bound for everything else. The task waited 5 h 31 min, most of it with the device `ONLINE` and the queue not moving. All 4 predictions match the analytic model, but the ⟨Z⟩ values are 5.5 shot-noise σ RMS from it (DM1 gate-noise floor: 3.57), and a noise model built from the published calibration of the qubits used accounts for one input and not the other three. See `docs/integration-notes/rigetti_cepheus.md`. Set the Phase 3 and Phase 4 caps from the billed number, not from an estimate.
- [x] Capture queue wait time separately from circuit wall-time in `RunRecord` (fields `queue_wait_s`, `device_runtime_s` exist in `TrainStats`; not yet populated from Braket task metadata). *(2026-12-14: still unpopulated, so the Cepheus record shows 0.0 for a 5.5-hour wait. `scripts/fetch_task_details.py` reads the task's created and ended times afterwards and stores them, with any queue samples, in a `.task_details.json` next to the record.)* *(Done 2026-12-19, schema v7: the runner timestamps the Braket SDK's own task events, which are the task's creation and every state the SDK sees while it polls for the result, and writes them as a `task_timing` block. `queue_wait_s` is the time before the RUNNING state and `device_runtime_s` the time in it; both are null when RUNNING was never seen, and no extra API call is made (`src/qmlsurvey/timing.py`). Tested offline with the SDK's own events. Not yet exercised on a paid task: the Garnet call below will be the first.)*
- [x] Record a pre-submission **device snapshot** (status, `is_available`, queue depth, UTC execution windows) in every `RunRecord` (`backends.device_snapshot`, schema v3). Submit inside the window: on 2026-10-03 Cepheus runs daily with gaps 07–09 and 19–21 UTC, IQM Garnet/Emerald weekdays only, AQT Ibex-Q1 four weekday windows, IonQ Forte near-24/7. rydberg-playground saw a 4-day wait on Aquila from submitting just after a window closed. *(Re-checked 2026-12-13: the Cepheus gaps are now 02–04 and 14–16 UTC, the IQM windows moved too, and IonQ Forte-1 is OFFLINE. Read windows from `doctor` at submission time, not from this file.)*
- [x] Borrow rydberg-playground's submit → manifest → fetch pattern (task ARNs written after every submission; results fetched only when all tasks are terminal) so a crash mid-run never loses paid tasks. The PennyLane plugin hides task handles, so this may need the Braket SDK directly for Phase 3 forward passes. *(2026-12-14: the Cepheus call kept a process blocked for 5.5 hours waiting on one task. It survived; had it died, the task would still have run and been charged with no record written. `scripts/fetch_task_details.py` can re-read a completed task's raw result, which covers recovery by hand but not this item.)* *(Done 2026-12-19 with [braket-ledger](https://github.com/darkforest-labs/braket-ledger)'s `open_manifest`: after the cost check and just before the run, every cloud-sim and QPU run opens a receipt, and the runner's Braket tracker writes each task into it the moment the SDK reports the task, so the PennyLane plugin did not have to be bypassed. Receipts hold task ARNs, so they go to `~/.qmlsurvey/manifests` (or `--manifest-dir`), outside the repository. If the receipt cannot be started the run stops before anything is submitted; a receipt problem during the wait is reported and does not end the wait. `scripts/fetch_task_details.py --manifest` reads the task a receipt names. Tested with replayed SDK events only: no paid task has gone through it yet.)*
- [x] Repeat once on **IQM Garnet** ($0.00145/shot, EU region) and once on **IonQ Forte-1** ($0.08/shot, slow but high fidelity). Three integration notes. *(2026-12-19, after the budget was raised, see the cap notes. Plan for Garnet: 4 inputs × 100 shots first ($0.88 as one program-set task; a first-contact check of a new device and gate set), then all 52 test inputs × 200 shots ($15.38), the shape of the second Cepheus call. Garnet runs on weekdays only, so not before Monday 2026-12-21 00:00 UTC. Forte-1 was OFFLINE on 2026-12-13, -18 and -19, its properties were last updated 2026-11-26, and it accepts no fewer than 100 shots per circuit at $0.08 a shot: the 4-input call would be $32.30, which does not fit the project cap. Not planned.)* *(2026-12-22: the first Garnet call is done, see `docs/integration-notes/iqm_garnet.md`. One program-set task, $0.88 by the SDK tracker as estimated, result back in under 7 s, 4 of 4 predictions matching the exact model, expectation values at about 0.79 of ideal (Cepheus: 0.57) with too few shots to separate that from the calibration model's 0.89. No runner change was needed; the two task-details scripts learned IQM's native gates. Project spend: $6.56 of $35.)* *(2026-12-22, later: the 52 × 200 call is done too. One task, $15.38 by the SDK tracker as estimated, 52 of 52 predictions matching the exact model (Cepheus: 51), expectation values at 0.83 of ideal against the calibration model's 0.89 and Cepheus's 0.57. Garnet is finished; AWS's billing estimate for the two calls is still to be read. IonQ Forte-1 stays not planned, so this item is closed with two devices instead of three.)*

**Exit:** three `docs/integration-notes/{rigetti_cepheus,iqm_garnet,ionq_forte_1}.md` files with billed cost, queue time, expectation-value agreement vs simulator, and any errors hit. SUMMARY.md updated. *(`rigetti_cepheus.md` written 2026-12-14, two calls. **Phase-3 spend: $5.19** ($0.47 + $4.72), by AWS's documented program-set price, by the SDK Tracker and, read 2026-12-19, by AWS's billing estimate for the account.)* *(`iqm_garnet.md` written 2026-12-22, two calls, $16.26 by the SDK Tracker. No `ionq_forte_1.md`: that device is not planned, see the item above.)*

**Hard cap:** $5 cumulative. *(2026-12-14: one further call was approved in advance with its cost stated: all 52 parity test inputs at 200 shots on Cepheus, $4.72, which takes the phase total to $5.19. That call has been made. No other spend above the cap is approved, so the IQM Garnet and IonQ Forte-1 repeats below need a new budget decision.)* *(2026-12-19: the owner raised the project cap to $35, see Phase 4. The two Garnet calls planned above come to $16.26 and would take Phase 3 to $21.45.)* *(2026-12-22: both Garnet calls made, $16.26 by the SDK tracker. **Phase-3 spend: $21.45; project spend: $21.94 of $35.**)*

---

## Phase 4 — Training on hardware, scoped (≤ $35 total across the project)

**Goal:** answer "can the hybrid model train end-to-end against a QPU at all?" — not "is it good."

- [ ] Pick the *single* (backend, task) pair with the best Phase-3 fidelity. Almost certainly `rigetti_cepheus × parity`.
- [ ] ~~Run **5 epochs** with shots=200, full QPU in the loop. Cost estimate: ~5 × ($0.085 + $0.30) ≈ $1.93 plus queue overhead.~~ That estimate assumed one task per epoch. With parameter-shift the real fan-out is `B × (1 + 2P)` tasks per step (P = 28): one epoch on the full parity batch is ≈ $4,600 on Cepheus, and **one gradient step on one input is 60 tasks ≈ $23**. *(2026-10-05 caveat: those two QPU figures are an unverified upper bound that assumes one $0.30 task fee per circuit, as on SV1. With program sets, which every in-catalog QPU advertises and the plugin uses automatically, they would be ≈ $1,050 and ≈ $5.50. See README "Cost reality". Not yet billed.)* Re-scoped question (2026-10-03): *does a single parameter-shift gradient computed on the QPU point the same way as the simulator's?* One input, one step, shots=200, compare the 56-entry gradient vector to `default.qubit` at the same shots and to analytic. Fits the cap once; do not repeat.
- [ ] Alternative within budget: train end-to-end on **SV1** with a 2-input micro-batch (≈ $0.45/epoch) to show the hybrid loop closes on a cloud device at all; keep QPU for the single-step comparison above.
- [ ] Compare against (a) same model trained on `default.qubit` with shots=200 (shot-noise-only), (b) same model trained noise-free, (c) parameter-matched MLP. Already automatic via `MatchedMLP` for (c); add (a) and (b) as additional records with a shared `experiment_group` field.
- [ ] If gradients are dominated by shot noise (very likely), document it. Don't grind epochs hoping it converges; that's burning money to confirm a known phenomenon.

**Exit:** one honest `docs/integration-notes/training-on-qpu.md` saying what worked, what didn't, and what it cost.

**Hard cap:** $35 cumulative across the project to date *(raised from $25 by the owner on 2026-12-19; spent by then: $5.68, of which $0.49 on the simulators and $5.19 on Cepheus)*. Phase 4 is to be re-assessed, with the Garnet results in hand, before anything is submitted. Under the upper-bound cost model the single-step QPU run above consumes almost all of it; under the program-set model it is about a fifth. Do not change this cap until the Phase 3 measurement call has produced a billed number; confirm before submitting.

---

## Phase 5 — Synthesis

**Goal:** produce the artifact a stranger would actually read.

- [ ] `results/SUMMARY.md` regenerated from all `RunRecord` JSONs, with one row per (backend, task) showing: quantum acc, classical-matched acc, params, shots, wall time, queue time, billed cost.
- [ ] `docs/findings.md`: **what we learned about integration**, written as what was done and observed, not interpretation. Defensible-claim examples: "Adding a Braket cloud-sim backend required N lines of code and one IAM policy change." "Wall-clock per epoch on Rigetti Cepheus-1-108Q at 200 shots was X seconds, of which Y was queue time." "On parity at this scale, the classical baseline matches or exceeds quantum across all backends tested."
- [ ] What this is **not**: a benchmark paper, a claim about QML performance trends, or anything generalizable beyond "a small hybrid model on these QPUs as of \[date]."
- [ ] Tag a `v0.1.0` release pinning the schema and result set.

**Exit:** repo is in a state where the README, SUMMARY, and integration notes are mutually consistent and a skeptical domain reader wouldn't bounce off it as overclaiming.

---

## Cross-cutting work (any phase)

- **Cost discipline.** Treat `--max-cost-usd` as the contract. Never raise the cap to make a run go through; inspect the estimator instead.
- **Schema stability.** Bump `schema_version` if `RunRecord` fields change; keep a migration path for old JSONs in the rollup.
- **LOC budget.** README targets ~600 LOC. New code (doctor script, rollup, schema test) puts pressure on this — prefer extending existing modules over adding new ones.
- **Backend additions.** New backend = new `BackendInfo` in `CATALOG` + one branch in `backends.get_device` + one integration note. Refuse to add anything else; that's the discipline that makes the swap-point claim true.
- **Honest-description check before any external write-up.** Anything in `docs/findings.md` or a future webpage description must report what was measured, separate it from interpretation, and never present a simulator run as a hardware result. Every sentence should be defensible to a skeptical domain reader.

---

## Out of scope (call it explicitly)

- IBM Quantum, Quantinuum, Pasqal, neutral-atom, photonic backends. They require different SDKs and break the "one swap point" claim. Mention as future work, don't start. This includes **QuEra Aquila**, which *is* on Braket but is an Analog Hamiltonian Simulation (neutral-atom) device, not a gate-model QPU — deliberately omitted from `catalog.py`.
- Error mitigation, circuit cutting, ZNE, etc. Those are research projects, not integration surveys.
- Anything labeled "quantum advantage." Not the question being asked here.
