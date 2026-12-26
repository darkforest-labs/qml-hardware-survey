# Re-analysis of the stored hardware data, 2026-12-25

Free, offline analyses made after `v0.1.0`, on two sources: the raw counts,
compiled circuits, calibration snapshots and run records already stored in this
repository (`results/phase3`, `results/phase4`), and one public dataset of
queue observations. No paid call was made and nothing was submitted to any
device. Dates are UTC.

**What kind of work this is.** A second look at data the survey had already
paid for. Each analysis was chosen because a published paper asks the question
it answers; the paper is named where it is used. It is not a benchmark of
either device and it makes no claim beyond the tasks described. The papers
came from an arXiv scan of the same date, in
[`docs/arxiv-scan-2026-12-25/`](arxiv-scan-2026-12-25/README.md), which also
lists the candidate follow-up runs and what the stored data cannot settle.

**How to read the numbers.** Every hardware figure comes from three paid calls
per device (four tasks): 4 circuits x 100 shots, 52 x 200 and 57 x 200, on 4
qubits, one circuit family, one or two days per device. The figures describe
those tasks. They do not characterise a device. A p-value quoted as 0.0002,
0.0005 or 0.0025 is the smallest the resampling could return (no simulated
value as extreme as the observed one), so read it as "below that".

**Where to check.** Scripts and their JSON outputs are in `analysis/`, and
`analysis/README.md` gives the command for each. The scripts are seeded; run
again on 2026-12-25 after a clean-up, they returned every stored number
unchanged. Sentences that interpret instead of report begin with "Reading:".

**What was checked about the papers.** Statements about a paper were compared
on 2026-12-25 with its arXiv abstract, and with its full text where a detail
is not in the abstract (the two December preprints in section D, QuantumNAT,
QOC, and Qin, Chen and Li). Where a statement rests on a search that found
nothing, the text says how partial the search was.

**How it was made.** By the repository owner working with an AI coding agent
(Claude), in one session. Nobody else has reviewed it.

---

## A. Why the first Cepheus task waited 5.5 hours

`docs/findings.md` lists this as an open question. A public dataset answers
part of it.

**Source.** V. Sochat, "Quantum vendor queue observations: minute-resolution
queue depth, pending jobs, and advertised wait across Braket, IBM, and IonQ",
Zenodo, published 2026-12-20, DOI
[10.5281/zenodo.25464689](https://doi.org/10.5281/zenodo.25464689),
CC-BY-4.0. File used: `braket.csv.gz`, one sample a minute of each Braket
QPU's status, in-window flag and queue counts, from 2026-10-14 to 2026-12-19
(86,157 samples for Cepheus). The file is not stored here;
`analysis/README.md` says how to fetch it and gives its checksum. Scripts:
`analysis/2026-12-25-queue-stall/`.

**What the dataset shows for the night of the task.**

- 2026-12-13, 16:00 to 16:02: after its scheduled 14:00 to 16:00 pause,
  Cepheus cleared a queue of 62 in two minutes.
- From 16:02 on 12-13 to 07:27 on 12-14, 15 h 25 min, the normal queue count
  fell four times, by five tasks in all (one at 21:52, one at 22:39, two at
  23:06, one at 06:18), while it grew from 0 to 114. A burst took it from 24
  to 80 between 23:46 and 23:48. The device reported `ONLINE` and in-window
  for 13 h 24 min of that stretch (everything but the scheduled 02:00 to 04:00
  pause).
- From 07:27 to 07:32 the queue of 114 emptied in five minutes.
- The project's task was created at 01:56:27, when the queue was 90, and
  ended at 07:27:42, in the first minute of the drain.
- The project's own eight observations of that queue (80 at 00:10, 88 at
  01:42, 90 at 01:55, 91 at 02:08, 99 at 05:19, 114 at 07:04 and 07:24, 0 at
  07:34; the table in `integration-notes/rigetti_cepheus.md`) agree with the
  dataset at every point.

**Reading.** The task's reported position, 91 for five hours, was accurate:
nothing ahead of it moved. The wait was a device-wide stall that had begun
about ten hours before the task was submitted, while the device advertised
`ONLINE`. It was not specific to this task, account or circuit. Why the device
was not executing is not in the dataset; that part of the open question
stands. The five small falls may be cancellations and not executions; the data
cannot tell.

**How common this is (66 days of the same dataset).** "Stall" below means:
device `ONLINE` and in-window, normal queue not empty, and the count never
falls from one minute to the next, for at least the stated time. A fall hidden
by an arrival in the same minute would be missed, so these are stretches with
no visible progress.

| device | hours `ONLINE` and in-window | of which the queue was not empty | in stalls of 60+ min | stalls of 2+ h | stalls of 4+ h |
|---|---|---|---|---|---|
| Rigetti Cepheus-1-108Q | 1,155 | 325 (28%) | 160 h (49% of the time with a queue) | 24 | 7 |
| IQM Garnet | 823 | 160 (19%) | 73 h (46%) | 9 | 1 |
| IonQ Forte-1 (via Braket) | 777 | 415 (53%) | 333 h (80%) | 56 | 25 |

At a minute chosen at random among those with a queue of at least one task,
the time until the count next fell was:

| device | condition | median | 90th percentile | over 1 h | over 3 h |
|---|---|---|---|---|---|
| Cepheus | any such minute | 26 min | 189 min | 31% | 11% |
| Cepheus | count has not fallen in the last 30 min | 54 min | 248 min | 47% | 19% |
| Garnet | any such minute | 20 min | 130 min | 26% | 6% |
| Garnet | count has not fallen in the last 30 min | 45 min | 190 min | 39% | 10% |

**The project's own six QPU submissions next to this.** Five were made with an
empty queue and returned in 5 seconds to 4.6 minutes. One was made with a
queue of 90 that had not moved for two hours and returned in 5.5 hours.
`docs/findings.md` says the queue figures "did not predict which". The figures
read at submission did not; the history of the count would have, since the
queue had only risen since 16:02 the previous day.

**Next to the literature.** Ravi et al. (arXiv:2203.13121) analyse job and
queue behaviour on IBM's cloud. Sochat and Milroy (arXiv:2607.09151) present a
scheduler for hybrid workloads and report its gains under short and under long
QPU queues. What is added here is one documented case, on another provider, of
a task-level record (timestamps, queue position, device status) matched to an
independent minute-resolution record: the status field said `ONLINE`
throughout a 13-hour stretch in which almost nothing ran. It is one case, plus
base rates from someone else's data. It is not a workload study.

**A rule that follows, for any future paid call.** Submit when the queue is
empty (72% of Cepheus's up-time and 81% of Garnet's, from the first table), or
when the count has visibly fallen in the last few minutes. `ONLINE` and
in-window is not evidence that the device is taking work.

---

## B. Is the device's output a fixed linear map of the exact output?

**The claim tested.** QuantumNAT (Wang et al., arXiv:2110.11331) states that
noise turns a measured expectation value `y` into `gamma * y + beta`
(Theorem 3.1) and builds a normalisation of the outputs over a batch on it,
evaluated on IBM devices. In the theorem `gamma` does not depend on the input
and `beta` may. The normalisation needs more than that: one scale and one
offset per qubit that serve every input in a batch. That stronger, practical
form is what is tested here.

**Data.** The two 52-input forward passes at 200 shots (Cepheus 2026-12-14,
Garnet 2026-12-22): 208 per-qubit `<Z>` values per device, next to the exact
values. The 52 test inputs are 14 distinct circuits. Script:
`forward_pass_tests.py`. Chi-square is the sum of squared residuals in units
of sampling error; 1.0 per degree of freedom is sampling error alone. P-values
are from 4,000 simulated data sets drawn from the fitted description and
refitted.

| description of device `<Z>` | Cepheus: chi-square per degree of freedom, by qubit | Cepheus p | Garnet: by qubit | Garnet p |
|---|---|---|---|---|
| one shrink factor for all four qubits (0.577; 0.842) | 1.61, 2.46, 2.04, 1.97 | below 0.0005 | 1.39, 0.93, 1.23, 2.41 | below 0.0005 |
| one factor per qubit | 1.57, 2.08, 1.84, 1.54 | below 0.0005 | 1.36, 0.86, 1.19, 2.14 | 0.0005 |
| one factor and one offset per qubit | 1.56, 1.71, 1.81, 1.24 | below 0.0005 | 1.39, 0.83, 1.01, 0.97 | 0.29 |

Fitted factor and offset per qubit: Cepheus factors 0.564, 0.605, 0.617, 0.537
with offsets -0.015, +0.048, +0.019, +0.036; Garnet factors 0.868, 0.876,
0.837, 0.816 with offsets 0.000, -0.017, +0.033, +0.055.

**Batch normalisation itself.** After each qubit's 52 outputs are centred and
scaled to unit spread, the RMS difference between device and exact values is
0.264 on Cepheus, against 0.208 from sampling alone (95% of simulated values
between 0.185 and 0.231; p below 0.0005), and 0.136 on Garnet against 0.133
from sampling alone (0.118 to 0.149; p = 0.36).

**Reading.** On Garnet, at 200 shots, one scale and one offset per qubit
describe all 52 outputs to within sampling error, and normalising over the
batch removes the device's effect to within sampling error. A single shrink
factor for all qubits, with no offsets, does not (one qubit carries the
misfit). On Cepheus no fixed linear map fits: what is left over is about 1.25
to 1.35 times the sampling error on three of the four qubits, and
normalisation leaves a difference beyond sampling. Limits: one circuit family,
14 distinct inputs, 200 shots, one day per device. "Describes" means "not
distinguishable at this shot count".

---

## C. If noise only shrank the outputs, which inputs would change class?

LaRose and Coyle (arXiv:2003.01695) study which inputs keep their class under
noise. This is the simplest version of that question for the model here.

**Set-up.** The decoder is linear, so the class margin is `w . z + b`; `w` and
`b` were recovered exactly from the stored logits (margin weights -2.67,
-2.89, +2.46, -2.38; bias +0.54). If noise only multiplied every `<Z>` by `f`,
the margin would become `f * (w . z) + b`, and an input can change class only
where the bias pulls against it. Script: `forward_pass_tests.py`.

**Findings.**

- Under pure shrinkage no test input changes class until `f` falls below
  0.254; accuracy would stay 52 of 52 down to there, 50 of 52 at 0.2 and 27 of
  52 at 0.1. The devices' shrink factors were 0.58 and 0.84. The smallest
  exact margin among the 52 inputs is 1.60; the median is 4.45.
- Garnet: no input changed class, as pure shrinkage predicts. Device margins
  sit 1.04 sampling units RMS from the shrink-only prediction (median margin
  3.70 measured, 3.73 predicted).
- Cepheus: one input changed class (index 18, the smallest exact margin,
  -1.60). Pure shrinkage predicts a margin of about -0.70 for it; the device
  returned +0.34 with a sampling standard deviation of 0.43, about 2.4
  standard deviations away. Over all 52 inputs the device margins sit 1.48
  sampling units RMS from the shrink-only prediction (median 2.26 measured,
  2.40 predicted).

**Reading.** Shrinkage explains why the classification survived (the trained
model has no input near its boundary), and it explains Garnet's margins to
sampling error. It does not explain the one change on Cepheus: that needed the
part of the noise that is not a shrink. This trained parity model is a poor
testbed for the per-input question, because it has 14 distinct inputs and none
within reach of the boundary. A model and data set with many near-boundary
inputs would be needed.

---

## D. Two December 2026 preprints that report on the same devices

**Mahapatra, Bhattacharya and Räsänen, "Quantum FinOps: A Working Definition
and Capability Map from Quantum Execution Cost" (arXiv:2612.25351,
2026-12-15).** Checked against the full text.

- 48 of its 50 jobs on Rigetti Cepheus-1-108Q, sent through another provider's
  client (Open Quantum), returned outcomes that did not match their circuits:
  the all-zero outcome took 55 to 95% of shots, and no GHZ job returned the
  all-ones outcome. All 48 were recorded as completed and quoted the expected
  charge. The authors write that the cause "remains undetermined" and that
  they have not established whether their own use of the client's lower-level
  calls produced it. They suggest a low-cost validation circuit before later
  submissions.
- Its Amazon Braket evidence is one 100-shot task on Cepheus ($0.3425) and two
  SV1 tasks. It reports that neither the billing exports nor the task result
  gave execution time, queue time or an estimate before execution, and that
  circuit batching was not evaluated. Braket program sets are not mentioned.
- Reading: the ten paid calls recorded in this repository are measurements of
  what that study left out on Braket: one fee per program set of up to 100
  circuits, an estimate before submission that matched to the cent, and task
  timing (`docs/findings.md`, sections 2 and 3).
- Reading: this project's first Cepheus call also returned an outcome its
  circuit does not produce, in 12 to 21% of shots, through a different route
  (Braket, PennyLane) and with a different signature (excess all-ones, not
  all-zeros). Two reports of wrong-looking Cepheus outputs in December 2026
  are not the same failure, and neither has a cause. A circuit with a known
  answer inside each paid batch would catch both kinds.

**Saad, "Calibration-Based Noisy Simulators versus Real Quantum Hardware
Across Sessions" (arXiv:2612.15947, 2026-12-10).** Checked against the full
text.

- The paper compares simulators built from calibration data with two IBM
  devices and IQM Garnet over seven sessions, and finds that the simulator
  over-predicts fidelity on all three. It fits one scale factor for two-qubit
  gate error and one for readout error per device; for Garnet the fitted pair
  is (1.5, 1.0).
- This is the closest earlier work to this project's finding that both devices
  were noisier than their published calibration predicts. The project's
  gate-error factor on Garnet (1.5 on the coarse grid of `docs/findings.md`,
  1.6 here) is close to that 1.5. The two are defined differently (here every
  gate error is scaled and readout is left alone), so this is agreement in
  size, not a like-for-like replication. The Cepheus factors (2.1 to 2.9) have
  no counterpart in that paper, which covers no Rigetti device.

---

## E. Does the device noise look like global white noise?

**The questions tested.**

1. Is "exact distribution mixed with the uniform distribution" a good
   description of what a shallow, structured, non-random circuit returns on
   hardware? Dalzell et al. (arXiv:2111.14907) prove it for random circuits.
   Foldager and Koczor (arXiv:2302.00881) find, in simulation, that for
   practical shallow circuits white noise is in certain cases a bad
   approximation. A partial search on 2026-12-25 (titles of papers citing
   them) found no hardware test; one may exist.
2. Under global depolarizing noise every set of outcomes keeps the same
   fraction of its noiseless value as the expectation values do. Fahim and
   Hossain (arXiv:2611.10529) tested that on one IBM device at 12 qubits and
   found that the optimum kept far less.
3. Does the global-depolarizing factor fluctuate from circuit to circuit, as
   in the phenomenological model of Qin, Chen and Li (arXiv:2112.06255)?

**Method.** Script `white_noise_test.py`; raw counts of all 226 stored
circuits, in six task groups. Descriptions compared, each fitted by maximum
likelihood to a whole group:

- `white`: `f` x exact + (1 - `f`) x uniform (one number per group);
- `white + readout`: the same followed by the published readout flips;
- `calibration`: the repository's noise model built from the published
  calibration (depolarizing after every pulse and every `cz`, readout flip);
- `calibration, fitted`: the same with all gate errors multiplied by one
  fitted factor.

Noisy simulations use `fastsim.py`, which agrees with the Braket SDK's
simulator to about 2e-15 (section G). Fit quality is judged by resampling from each
fitted description 400 times and refitting. The two 4-circuit calls are too
small to judge and are left out of the tables. The first Cepheus call, the one
with the anomalous `1111` outcome, fits nothing: mean total variation distance
0.25 against 0.14 from sampling.

**E1. Which description fits the counts best.** Log-likelihood differences are
for the whole group (10,400 or 11,400 shots); positive means the first-named
description is better.

| group | white-noise `f` | fitted gate-error factor | calibration, fitted minus white | white minus calibration as published | mean total variation distance to the device: white / calibration fitted / calibration as published | from sampling alone |
|---|---|---|---|---|---|---|
| Cepheus forward, 52 x 200 (qubits 6, 7, 15, 16; 2026-12-14) | 0.603 | 2.125 | +73 | +281 | 0.121 / 0.119 / 0.152 | 0.090 |
| Cepheus gradient, 57 x 200 (qubits 94, 95, 103, 104; 2026-12-22) | 0.628 | 2.875 | +56 | +293 | 0.131 / 0.126 / 0.158 | 0.098 |
| Garnet forward, 52 x 200 (qubits 9, 10, 14, 15; 2026-12-22) | 0.853 | 1.625 | +19 | +20 | 0.084 / 0.084 / 0.086 | 0.072 |
| Garnet gradient, 57 x 200 (same qubits and day) | 0.863 | 1.625 | +14 | +11 | 0.101 / 0.100 / 0.101 | 0.090 |

- Every description is rejected by the fit test in all four groups (p below
  0.0025): none reproduces the counts to within sampling error.
- One number, with no knowledge of the device, describes the counts better
  than the vendor's published calibration does on Cepheus (by 281 and 293
  log-likelihood units) and slightly better on Garnet (20 and 11).
- The calibration model with one fitted factor is better still, by a modest
  margin (14 to 73 units).
- Adding the published readout flips to the white-noise description makes the
  fit worse in three of the four groups (by 89, 51 and 7 units; better by 19
  in the Cepheus gradient group).
- The fitted gate-error factors (2.1 and 2.9 on Cepheus on two qubit sets and
  days; 1.6 on Garnet twice) agree with the factors 2 and 1.5 in
  `docs/findings.md`, which used a coarser grid.

**E2. How much of each kind of signal survives (no noise model needed).** The
kept fraction is the least-squares slope of the measured value against the
exact value over all circuits of the group, for Z-strings on 1, 2, 3 and 4
qubits, and for the probability (above uniform) of the outcome the exact
circuit makes most likely. Global white noise predicts the same fraction in
every column. Noise that acted on each qubit independently just before readout
would give roughly the single-qubit fraction to the power of the string's
weight (for 0.58: 0.33, 0.19, 0.11).

| group | 1 qubit | 2 qubits | 3 qubits | 4 qubits | most likely outcome | standard errors |
|---|---|---|---|---|---|---|
| Cepheus forward | 0.577 | 0.616 | 0.624 | 0.589 | 0.613 | 0.006 to 0.013 |
| the same, calibration model with fitted factor | 0.567 | 0.601 | 0.589 | 0.530 | 0.583 | |
| Garnet forward | 0.842 | 0.865 | 0.846 | 0.859 | 0.861 | 0.005 to 0.010 |
| the same, calibration model with fitted factor | 0.844 | 0.852 | 0.832 | 0.803 | 0.841 | |
| Cepheus gradient | 0.595 | 0.640 | 0.601 | 0.525 | 0.591 | 0.008 to 0.019 |
| Garnet gradient | 0.786 | 0.866 | 0.815 | 0.864 | 0.806 | 0.007 to 0.018 |

- On both devices, strings on two, three and four qubits keep as much as
  single-qubit values do, or slightly more. The spread across the five columns
  is 0.05 on Cepheus's forward pass and 0.02 on Garnet's.
- The most likely outcome keeps the same fraction as the single-qubit
  expectation values to within 6% (ratios 1.06, 1.02, 0.99, 1.03). On Fahim
  and Hossain's 12-qubit IBM circuits the two differed widely (the probability
  of the optimum kept 5 to 15% where the mean gap kept 29 to 46%, by their
  abstract). Here, at 4 qubits and 8 `cz` gates, on two other vendors'
  devices, they agree.
- This flat pattern does not by itself show the noise is global: for this
  circuit the strictly local calibration model also predicts nearly equal
  fractions (second and fourth rows). It under-predicts the four-qubit string
  on both devices (0.530 against 0.589 measured on Cepheus, 0.803 against
  0.859 on Garnet; 4 to 6 standard errors).

**E3. Does one `f` serve every circuit?** A separate `f` per circuit against
one `f` per group (white + readout family), judged by a likelihood-ratio test
with the same resampling.

| group | mean `f` | spread of per-circuit `f` (sd) | spread sampling alone would give | spread beyond sampling | p |
|---|---|---|---|---|---|
| Cepheus forward (14 distinct circuits) | 0.646 | 0.071 | 0.049 | 0.052, 8% of the mean | below 0.0025 |
| Garnet forward (14 distinct circuits) | 0.886 | 0.046 | 0.035 | 0.029, 3% of the mean | below 0.0025 |
| Cepheus gradient (one circuit and its 56 shifted copies) | 0.691 | 0.062 | 0.061 | 0.011 | 0.40 |
| Garnet gradient (the same) | 0.905 | 0.055 | 0.046 | 0.031 | 0.02 |

- Across different inputs the factor varies by more than sampling explains on
  both devices. Among the shifted copies of one circuit it varies little or
  not detectably.

**Reading (section E).**

- For these 4-qubit, 8-`cz` circuits white noise is a serviceable one-number
  summary and a better one than the published calibration, but it is not exact
  on either device, and its factor depends on the circuit. That is a hardware
  data point for the Foldager and Koczor question on two non-IBM devices. It
  does not test their scaling results, which need a range of depths and
  widths.
- For mitigation by rescaling (Urbanek et al., arXiv:2103.08591; Vovrosh et
  al., arXiv:2101.01690): a factor estimated on one circuit and applied to
  another of the same shape would carry a relative error of about 8% on
  Cepheus and 3% on Garnet from the circuit-to-circuit spread alone, before
  sampling error.
- A circuit-dependent fluctuation of the kind Qin, Chen and Li's model has is
  visible here across inputs, with those sizes.
- Limits: one circuit family; `f` and the factor were fitted on the same data
  they are judged on (section H has held-out versions); three different qubit
  sets on Cepheus and one on Garnet; one or two days per device.

---

## F. The two stored hardware gradients

**The questions tested.**

1. Does hardware noise only rescale a gradient, or also rotate it? Under
   global depolarizing noise it is only rescaled. Sharma et al.
   (arXiv:1908.04416) prove that the optimal parameters of variational
   compiling are unaffected by a broad class of incoherent noise, show it on a
   noisy simulator, and speculate that the resilience is general. Mele et al.
   (arXiv:2403.13927) show that noise truncates most circuits to an effective
   logarithmic depth when expectation values are estimated; if so, how much of
   a derivative survives should depend on the layer its parameter sits in.
2. QOC (Wang et al., arXiv:2202.13239) prunes small gradients on the ground
   that they carry larger relative errors on real machines; its experiments
   are on IBM devices. Is that an effect of the hardware or of sampling?
3. Shot-frugal optimizers (Sweke et al., arXiv:1910.01155; iCANS,
   arXiv:1909.09083; gCANS, arXiv:2108.10434) set shot counts from sampling
   variance. On a device the estimate also carries an error that more shots do
   not remove. At what shot count are the two equal?

**Data and method.** Script `gradient_tests.py` (numpy only). One gradient per
device, 2026-12-22: the forward circuit and 56 shifted circuits at 200 shots.
The Jacobian (4 outputs x 28 circuit angles, 112 entries, 87 of them nonzero
in exact arithmetic) is rebuilt from the counts, and the loss gradient over
all 54 parameters from it by the chain rule; the script reproduces the
record's own exact and device gradients to 1e-7 before using them. Reference
ranges come from 2,000 simulated 200-shot data sets each for: the exact
circuit (sampling only); white noise (a pure rescale); and the calibration
noise model with the gate-error factor fitted to that device's forward pass
(2.125 for Cepheus, 1.625 for Garnet), which uses nothing from the gradient
data. Ranges in brackets are the central 95% of the simulated values.

**F1. Rescale or rotate (Jacobian).** `s` is the single factor that best maps
the exact Jacobian onto the device's. "Left over" is the squared distance that
remains after that rescale.

| | Cepheus (qubits 94, 95, 103, 104) | Garnet (qubits 9, 10, 14, 15) |
|---|---|---|
| best rescale factor `s` | 0.567 | 0.798 |
| `s` predicted by the forward-fitted noise model | 0.631 [0.581, 0.679] | 0.843 [0.798, 0.888] |
| left over after the rescale | 0.480 | 0.274 |
| left over if the device were a pure rescale plus sampling | 0.265 [0.192, 0.347] | 0.258 [0.184, 0.343] |
| left over under the forward-fitted noise model | 0.272 [0.196, 0.361] | 0.258 [0.187, 0.349] |
| cosine of the device Jacobian with the exact one | 0.877 | 0.959 |
| the same under the forward-fitted noise model | 0.937 [0.916, 0.955] | 0.965 [0.953, 0.975] |
| kept fraction: encoding angles / first layer / second layer | 0.60 / 0.57 / 0.50 | 0.85 / 0.76 / 0.77 |
| the same, forward-fitted noise model without sampling | 0.64 / 0.64 / 0.59 | 0.85 / 0.85 / 0.83 |

- Garnet: the device Jacobian is the exact one rescaled, to within sampling
  error. Nothing is left over beyond what sampling leaves (0.274 against 0.18
  to 0.34), and the forward-fitted noise model predicts its cosine.
- Cepheus: a rescale is not enough. What is left over is about twice what
  sampling leaves (0.480 against 0.19 to 0.36; no simulated value reached it
  in 2,000), under white noise and under the forward-fitted noise model alike.
  The device Jacobian is shrunk and also turned.
- By position in the circuit: no trend that sampling cannot produce on either
  device. Each kept fraction carries about plus or minus 0.07 to 0.11, so this
  data cannot test a dependence on the layer; a range of depths would.
- On Garnet the derivatives shrank a little more than the same circuits'
  outcome distribution did (0.80 against a white-noise factor that implies
  0.885 [0.84, 0.93] for single-qubit values), and as much as those circuits'
  single-qubit expectation values (0.786, section E2).

**F2. Are small entries the unreliable ones?** Share of the 87 nonzero
Jacobian entries whose measured sign is right, split at the median.

| | sampling only (exact circuit) | Cepheus | Garnet |
|---|---|---|---|
| smaller half by exact size | 0.53 [0.37, 0.70] | 0.37 | 0.58 |
| larger half by exact size | 0.91 [0.84, 0.98] | 0.73 | 0.86 |
| smaller half by measured size (what an experimenter can see) | 0.57 [0.41, 0.72] | 0.42 | 0.65 |
| larger half by measured size | 0.88 [0.80, 0.98] | 0.68 | 0.80 |

- At 200 shots the smaller half is a coin toss on a noiseless simulator: the
  premise "small entries are unreliable" is true of sampling alone.
- Garnet adds nothing detectable to that: every share sits inside the
  sampling-only range (the last one at its lower edge).
- Cepheus is worse than sampling in both halves, and significantly so in the
  larger half (0.73 against 0.84 to 0.98; against the forward-fitted noise
  model 0.86 [0.77, 0.96]). The reliability lost to the device is not confined
  to small entries.
- Reading: on these two devices, at 200 shots, the case for pruning small
  gradients is a statement about shot count, not about hardware noise. This is
  one gradient per device at the initial weights, and Jacobian entries, not
  QOC's per-parameter magnitudes accumulated over training steps.

**F3. Sampling against device error.** The squared error of the device's
estimate against the exact value splits into a sampling part (estimated by
resampling the device's own counts) and the rest, which more shots would not
remove. A simulated device with sampling error only gives a "rest" of about
zero; its 95th percentile is quoted as the detection limit.

| quantity | device | squared error at 200 shots | sampling part | the rest | detection limit | shots at which the two are equal |
|---|---|---|---|---|---|---|
| Jacobian, 112 entries | Cepheus | 1.408 | 0.266 | 1.142 (81%) | 0.086 | about 47 |
| | Garnet | 0.476 | 0.263 | 0.213 (45%) | 0.076 | about 250 |
| loss gradient, 54 parameters | Cepheus | 0.1072 | 0.0186 | 0.0886 (83%) | 0.018 | about 42 |
| | Garnet | 0.0276 | 0.0192 | 0.0084 (30%) | 0.020 | not distinguishable from none |
| loss gradient, 24 circuit weights | Cepheus | 0.0184 | 0.0027 | 0.0157 (85%) | 0.0017 | about 35 |
| | Garnet | 0.0062 | 0.0028 | 0.0034 (55%) | 0.0015 | about 160 |

- Most of "the rest" is the shrink, which changes the gradient's length and
  not its direction: of the Jacobian's 1.142 on Cepheus, 0.93 is the rescale
  and about 0.21 is beyond it; of Garnet's 0.213, 0.20 is the rescale and
  nothing detectable is beyond it.
- For direction alone, then: on Cepheus the device's turn (about 0.21) and
  sampling (about 0.27) are of the same size at 200 shots, so more than a few
  hundred shots per circuit would buy little; on Garnet sampling was still the
  only detectable error in the direction at 200 shots.
- For length: on Cepheus device error overtakes sampling at about 40 to 50
  shots per circuit, on Garnet at a few hundred. A shot-allocation rule that
  reads only the sampling variance would, on these figures, keep adding shots
  on Cepheus well past the point where they help.

**F4. Fewer shots (simulated, not measured).** Mean cosine between an
`n`-shot gradient and the exact one, over all 54 parameters and over the 24
circuit weights, from 500 simulated gradients each. Hardware was measured at
200 shots only; the other rows are what the forward-fitted noise model
implies. The exact-circuit column is the mean of two runs of 500, which differ
by 0.02 at one shot.

| shots per circuit | exact circuit: all / circuit weights | Cepheus-like noise | Garnet-like noise |
|---|---|---|---|
| 1 | 0.46 / 0.26 | 0.38 / 0.17 | 0.43 / 0.22 |
| 10 | 0.86 / 0.64 | 0.79 / 0.46 | 0.84 / 0.57 |
| 50 | 0.97 / 0.88 | 0.93 / 0.77 | 0.96 / 0.85 |
| 200 | 0.99 / 0.97 | 0.97 / 0.92 | 0.99 / 0.95 |
| 1,000 | 1.00 / 0.99 | 0.98 / 0.98 | 1.00 / 0.99 |
| no sampling error | 1 / 1 | 0.98 / 1.00 | 1.00 / 1.00 |
| measured on the device at 200 | | 0.955 / 0.792 | 0.991 / 0.938 |

- Garnet's measured values agree with its model. Cepheus's circuit-weight
  cosine (0.79) is well below its model's (0.92): the depolarizing model can
  shrink the circuit-weight gradient but cannot turn it (1.00 without
  sampling), and the device turned it. `docs/findings.md` already notes this
  as the one figure of twelve the model missed; the test above shows it is not
  a sampling accident.
- On single-shot estimates (Sweke et al.): the model says a single-shot
  gradient under Garnet-like noise loses little direction against a noiseless
  single-shot gradient (0.43 against 0.45 in the same run). That is a
  prediction from a model, not a result. No hardware was run below 200 shots.

**Reading (section F).** The two devices differ in kind, not only in degree.
Garnet behaved like "exact, shrunk, plus sampling" in every test here, which
is what the global-depolarizing picture and a calibration model with one
fitted factor both predict. Cepheus, on that day and those four qubits, also
turned the gradient, beyond what either description produces. Section H tests
some candidates for what did it and does not find it. Limits: one gradient per
device, one input, initial weights, 200 shots, one day.

---

## G. The simulator used, and what it was checked against

The Braket SDK's local density-matrix simulator took about 4.7 seconds per
noisy 4-qubit circuit on the laptop used, while it was busy with other work.
The analyses in sections E, F and H need thousands of noisy simulations, so
`fastsim.py` applies the same gates and noise channels with numpy; it took 3
to 35 ms per circuit, depending on what else the machine was doing.

- `fastsim.py` against the Braket SDK's simulator, on the first and last
  stored circuit of each of the four forward tasks (submitted program,
  compiled program, compiled program with calibration noise), and once with
  the noise scaled without rebuilding the circuit: the largest difference in
  any outcome probability is 2.2e-15. Run `python fastsim.py <repo root>` to
  repeat it; `tests/test_analysis_scripts.py` repeats part of it in CI.
- The batch simulator in `coherent_fit.py` (section H) against `fastsim`, and
  for its coherent terms against a plain one-circuit implementation: below
  1e-10 is asserted on every run; the outputs record the values, which are
  2.1e-15 or smaller.
- `gradient_tests.py` and `forward_pass_tests.py` need numpy only and run in
  seconds.

---

## H. What is beyond the calibration model?

**Why.** Section F leaves a turned gradient on Cepheus that no depolarizing
model produces. The usual candidates are coherent errors and crosstalk. The
test here: add terms to the calibration noise model, fit them on some
circuits, score them on others, and see whether any accounts for the turn.
Sakai and Yamashiro (arXiv:2612.06305) learn a device-wide noise model from
the counts of many circuits and test it on Google's Quantum Virtual Machine,
whose noise is known. This is a much smaller exercise of the same kind, on
hardware counts.

**Method.** Scripts `coherent_fit.py`, `coherent_multistart.py` and
`published_asymmetry_test.py` (numpy and scipy, offline). Each model is the
repository's calibration model with every gate-error probability multiplied by
one fitted factor, plus one family of extra terms. It is fitted by maximum
likelihood on half of a task's circuits and scored on the other half, both
ways round. Halves keep related circuits together: both shifted circuits of an
angle in the gradient tasks, all repeats of an input in the forward tasks. The
families:

- coherent: a conditional-phase error on each `cz` pair (4 numbers); a z
  rotation on each wire after each `cz` on it (4); a fractional over-rotation
  of each wire's pulses (4); all twelve together;
- readout: a fitted symmetric flip probability per wire (4); the same with
  reading a 1 allowed to fail at a different rate from reading a 0 (8); the
  same with each wire's flip probability also depending on which other wires
  hold a 1 (20).

The coherent fits were repeated from nine starting points per half, and the
optimum that fits the training half best is the one scored.

**H1. Held-out log-likelihood, relative to the one-factor model.** Positive
means the model describes circuits it was not fitted to better than the
one-factor model does. Each column is one task of about 11,000 shots.

| model (numbers fitted) | Cepheus gradient, 12-22 (qubits 94, 95, 104, 103) | Cepheus forward, 12-14 (qubits 7, 6, 15, 16) | Garnet gradient, 12-22 | Garnet forward, 12-22 |
|---|---|---|---|---|
| calibration as published (0) | -339 | -343 | -23 | -38 |
| white noise (1) | -59 | -76 | -12 | -21 |
| + `cz` conditional phase (5) | -41 | not run | -11 | not run |
| + z rotation after `cz` (5) | -21 | not run | -12 | not run |
| + pulse over-rotation (5) | -2 | not run | +7 | not run |
| + all three coherent families (13) | -41 | not run | -20 | not run |
| + fitted readout levels (5) | +10 | +15 | +10 | +17 |
| + readout with 0 and 1 misread at different rates (9) | +54 | +18 | +21 | +53 |
| + readout that also depends on the other wires' states (21) | +96 | +94 | +26 | +63 |

**Coherent errors.**

- None of the coherent families describes the other half better than the
  one-factor model on Cepheus. Each improves the fit to the half it is fitted
  on (by 5 to 52 units) and does worse on the other half.
- This is not the optimiser's doing. With nine starting points per half, the
  Cepheus conditional-phase fit returns phases of the same size and opposite
  sign on the two halves: about +19, +20, -3, -13 degrees on one and -19, -16,
  -2, +13 on the other, the second from all nine starts. One fixed conditional
  phase cannot have both signs, so whatever those fits pick up is not a fixed
  conditional phase.
- On Garnet the fitted coherent terms are small (phases of a few degrees,
  over-rotation of 1 to 2%). Over-rotation gains 7 units held out, all of it
  from one of the two halves, with the same signs in both; that is too little
  to call.

**Readout.**

- A fitted readout model describes held-out circuits better on both devices.
- On Garnet most of the gain is the difference between misreading a 1 and
  misreading a 0. The fit puts misreading a 0 at 0 to 0.6% and misreading a 1
  about 1.5 to 2.3 points higher on two of the four wires. The direction
  matches IQM's calibration, which publishes both rates for every qubit (0
  read as 1: 1.26, 1.08, 0.42, 2.18%; 1 read as 0: 3.54, 2.84, 2.56, 2.30%),
  while the repository's noise model uses one symmetric number per qubit taken
  from the published readout fidelity (0.88, 1.30, 1.08, 1.25%).
- The published pair of rates is not an improvement as it stands. Put into the
  model with nothing fitted but the gate-error factor, it predicts held-out
  circuits worse than the repository's symmetric number does (-36 on the
  gradient task, -25 on the forward task), because both published rates are
  larger than the counts support. Swapping the two rates is worse still (-49
  and -176), so the direction is right and the size is not. This agrees with
  `integration-notes/iqm_garnet.md`, which tested the published asymmetry and
  found that it does not explain the gap.
- Energy relaxation during the circuit also turns a 1 into a 0. The fit cannot
  tell that from a readout error, and the repository's model has no relaxation
  term.
- Terms for the other wires' states add little on Garnet (+5 and +10 for 12
  more numbers) and do not agree between the two halves (correlation 0.27 and
  0.49).
- **On Cepheus the terms for other wires' states carry most of the gain, in
  both tasks**, on different qubits and days: +96 against +54 without them,
  and +94 against +18. They agree between the two halves (correlation 0.86 and
  0.80). The largest: in the gradient task qubit 94 is misread 11 to 15 points
  more often when qubit 103 holds a 1; in the forward task qubit 7 is misread
  9 to 12 points more often when qubit 6 holds a 1. In both tasks the affected
  wire is wire 0, the target of the last CNOT of each layer, and in the
  gradient task the wire it depends on is that CNOT's control.
- Several fitted terms sit at the limits the fit allows, so values other than
  the largest ones should not be read as measurements.

**H2. Does any of this predict the turned Jacobian?** Each model's Jacobian is
built from its held-out predictions. The figure is the squared distance
between it and the device's Jacobian; the bracket is the range sampling alone
would leave if the model were right.

| model | Cepheus | Garnet |
|---|---|---|
| one factor | 0.465 [0.20, 0.36] | 0.284 [0.19, 0.35] |
| + `cz` conditional phase | 0.606 | 0.310 |
| + z rotation after `cz` | 0.613 | 0.316 |
| + pulse over-rotation | 0.536 | 0.287 |
| + readout with 0 and 1 at different rates | 0.470 | 0.281 |
| + readout that also depends on the other wires' states | 0.454 [0.20, 0.36] | 0.286 [0.19, 0.35] |

- Garnet's Jacobian is predicted to within sampling error by the one-factor
  model and by every single-family model.
- Cepheus's is predicted by none. The model that describes the counts best
  leaves the Jacobian as far from the device's as the one-factor model does,
  and the coherent models are further off.

**Reading (section H).**

- Three Cepheus tasks on three sets of qubits now show an error that depends
  on what other qubits hold: the `1111` outcome of the first call
  (`integration-notes/rigetti_cepheus.md`) and the fitted terms in the other
  two. The fit cannot tell a readout effect from a gate effect that acts only
  on certain states, for example a `cz` that loses population when both its
  qubits hold a 1; both come out as "this wire is misread when that one holds
  a 1". That the affected wire is the target of the circuit's last entangling
  gate is a reason to take the gate reading seriously.
- Preparing each of the 16 basis states with no entangling gate would separate
  the two, because only a readout effect survives without the gates. A null
  would not exclude an effect that has since been calibrated away.
- What turned the Cepheus gradient is still not identified. Fixed coherent
  errors of three kinds, readout levels, readout asymmetry and readout that
  depends on other qubits' states are excluded as the explanation, at the
  resolution of 56 circuits x 200 shots. One thing none of these models can
  represent is the device changing between circuits within the task, which
  would also look like a turn. A single gradient cannot separate that from a
  fixed distortion and a repeat can: a fixed distortion repeats its pattern
  and scatter does not.
- On transfer: on these two devices a few-parameter model with coherent terms,
  fitted to one half of a task, did not transfer to the other half, and a
  readout model did. Both halves share one circuit template, one day and one
  set of qubits, so this is the easiest transfer there is.
- Both follow-up runs named above are candidates in the roadmap's Phase 6.
  Neither has been approved or submitted.
- Limits: 2-fold scoring on 56 or 52 circuits; the two halves are not
  independent experiments; the readout terms are fitted through a gate-noise
  model that is itself approximate; the coherent families were scored on the
  gradient tasks only; no relaxation term was tried.
