# Gradients and trainability on noisy hardware: arXiv questions testable with the Braket setup

> **About this note.** One of five literature notes behind the [arXiv scan of 2026-12-25](README.md). An AI research agent (Claude) wrote it while reading arXiv through a web tool that summarises pages and often cuts them short; "I" and "my" below are the agent's. Paper IDs, quotations and numbers were afterwards checked against the papers themselves, as listed under [How this was made and checked](README.md#how-this-was-made-and-checked). Fit ratings, proposed experiments, cost estimates and "not found" statements are the agent's judgment and were not reviewed. Budget remarks describe the first cap ($45, closed at $44.51); a separate $25 cap has applied since 2026-12-25 and no run is approved ([ROADMAP](../../ROADMAP.md), Phase 6).

Notes dated 2026-12-25. 20 papers, numbered P1-P20 and grouped under the key question they bear on most.

**Verification.** Each listed paper's arXiv page was opened and ID, title and authors confirmed (abstract page for all). Open questions come from the arXiv HTML full text where stated. The web tool usually returned only the first ~100,000 characters, so later discussion sections were often not read. The quotations were checked against the papers afterwards (see the note above). "Fit" ratings, experiment designs, costs and pass/fail criteria are the researcher's own judgment, not the papers'.

**Cost formula.** Cepheus: $0.000425/shot + $0.30/task. Garnet: $0.00145/shot + $0.30/task. Costs below assume one program-set task.

**Ranked shortlist**

| Rank | Experiment | Papers | Cost |
|---|---|---|---|
| 1 | Re-analyse stored gradient counts: rescale vs rotate; small-entry relative error; first- vs second-layer shrink | P10, P3, P1 | free |
| 2 | Re-sample stored counts to emulate low-shot / adaptive-shot gradient estimators under real noise | P11, P12, P13 | free |
| 3 | 1-D cosine fits per parameter at noise-folding levels 1/3/5: amplitude, phase, offset | P8, P9, P4, P1 | ~$16 Cepheus, ~$53 Garnet |
| 4 | Direct gradient vs depth for first-layer and last-layer parameters | P1, P2, P3, P5 | ~$18-44 Cepheus |
| 5 | Error-mitigated vs raw gradient at equal total shots | P14 | ~$15-30 Cepheus |

## Noise-induced barren plateaus (NIBP): which predictions can 4-10 qubits probe?

### Takeaway
The live dispute is unital vs non-unital noise: the original NIBP theorem assumes local Pauli noise, later theory says amplitude-damping-like noise leaves a gradient floor (mostly in the last layers), and one 2026 IBM study reports saturation without measuring gradients directly. A direct, layer-resolved parameter-shift measurement on Rigetti or IQM is the best-matched new experiment found.

### Cited Findings

**P1. Noise-Induced Barren Plateaus in Variational Quantum Algorithms.** Wang, Fontana, Cerezo, Sharma, Sone, Cincio, Coles. 2020 (v6 2024; Nat. Commun. 12, 6961). arXiv:2007.14384 — [abs](https://arxiv.org/abs/2007.14384)
- Theorem 1: under local Pauli noise of strength q, every partial derivative is bounded by a term proportional to q^(cL+1), i.e. exponential decay in depth L. Outlook names "extending our results to more general (e.g., non-unital) noise models", "numerically testing the tightness of our bounds", and says "it is an open question as to whether or not error mitigation strategies can mitigate NIBPs" — [full text](https://arxiv.org/html/2007.14384)
- Already has a hardware check: IBM ibmq_montreal, HVA ansatz, 100 random parameter sets, 8192 shots; the mean partial derivative fell roughly exponentially with n until about n = 9, then hit the shot-noise floor — [full text](https://arxiv.org/html/2007.14384)

**P2. Experimental demonstration of the absence of noise-induced barren plateaus using information content landscape analysis.** Schmitt, Ekstrøm, Bottarelli, Bonet-Monroig. 2026. arXiv:2602.22851 — [abs](https://arxiv.org/abs/2602.22851)
- IBM devices (brisbane, kyiv, sherbrooke, fez), 8-102 qubits, up to 120 layers, 16,384+ shots. Gradient norms saturate beyond a characteristic runtime instead of decaying; attributed to T1-dominated non-unital noise. The gradient norm is **inferred** from cost values by Information Content Landscape Analysis, not measured — [full text](https://arxiv.org/html/2602.22851)
- Discussion: "the mere fact the a finite gradient is retained under amplitude damping, does not imply that such circuits are useful" (sic); Sec. II.7: "finding more accurate estimations of the theoretical threshold probability is important" — [full text](https://arxiv.org/html/2602.22851)
- OpenAlex lists only 2 citing works (a simulation preprint, P6, and a dissertation); neither is a hardware replication by title/abstract — [OpenAlex W7131872803](https://openalex.org/W7131872803)

**P3. Noise-induced shallow circuits and absence of barren plateaus.** Mele, Angrisani, Ghosh, Khatri, Eisert, Stilck França, Quek. 2024 (Nature Physics 22, 751, 2026). arXiv:2403.13927 — [abs](https://arxiv.org/abs/2403.13927)
- Predicts, for any non-unital non-replacer local noise and local cost functions, expected squared gradient norm Θ(1) at any depth, with only the last Θ(log n) layers trainable; global costs still vanish. Theory plus numerics, assumes 2-design two-qubit gates; no hardware seen in the part read — [full text](https://arxiv.org/html/2403.13927)

**P4. Beyond unital noise in variational quantum algorithms: noise-induced barren plateaus and limit sets.** Singkanipa, Lidar. 2024 (Quantum 9, 1617, 2025). arXiv:2402.08721 — [abs](https://arxiv.org/abs/2402.08721)
- "there is no guarantee of an NIBP in the non-unital case" (Sec. V.2); HS-contractive non-unital noise gives noise-induced limit sets (cost confined to an interval). Asks whether there is "an intermediate noise regime where we can train VQAs by exploiting noise". Numerics only — [full text](https://arxiv.org/html/2402.08721v5)

**P5. Emergence of noise-induced barren plateaus in arbitrary layered noise models.** Schumann, Wilhelm, Ciani. 2023 (v3 2024). arXiv:2310.08405 — [abs](https://arxiv.org/abs/2310.08405)
- For weak Lindbladian noise, gradient-variance decay tracks average purity decay, roughly (1 − 2p_eff)^ℓ. Explicit experimental suggestion: "it would be insightful to perform random QAOA experiments as that we numerically simulated" — [full text](https://arxiv.org/html/2310.08405)
- 39 citing works; the 15 most cited shown contain no hardware test of this proposal by title (rest not checked) — [OpenAlex W4400574615](https://openalex.org/W4400574615)

**P6. Zero- Versus Infinite-Temperature Damping in Variational Quantum Circuits: Feature Scale, Sampling Cost, and Frame Gauge.** V.-Q.-M. Nguyen, T.-V. Truong, H.-L. Nguyen, T.-K. Le. 2026. arXiv:2610.01466 — [abs](https://arxiv.org/abs/2610.01466)
- Predicts Pauli-twirled channels attenuate features (and gradients) geometrically with depth while amplitude damping leaves a floor. Leaves open "whether it survives on hardware, where damping comes with dephasing." Estimates about 1500 layers at 4 qubits are needed to see the separation at 10⁻³ damping per gate — [full text](https://arxiv.org/html/2610.01466)

**P7. Exploiting biased noise in variational quantum models.** van Rossum, Shrapnel, Gupta. 2025 (v2 2026). arXiv:2510.24050 — [abs](https://arxiv.org/abs/2510.24050)
- Predicts Pauli noise attenuates each Fourier coefficient's gradient, while amplitude damping adds lower-frequency terms from shorter effective depth and "preserves a richer gradient profile". Simulation only — [full text](https://arxiv.org/html/2510.24050)

### Inferences
- **P1 fit: medium.** A depth sweep reproduces a result already shown on IBM; value is cross-vendor replication. Test: 6 qubits, L = 1, 2, 4, 8; 20 fixed parameter sets; one last-layer derivative (2 circuits) = 160 circuits (two tasks) x 250 shots = 40,000 shots ≈ $17.6 Cepheus / $58.6 Garnet. For: mean |hw derivative / ideal derivative| falls geometrically in L. Against: it levels off above the shot floor.
- **P2 fit: high.** Different vendor and a direct gradient instead of an inferred one. Caveat: saturation appears at long runtimes; simulate amplitude damping + depolarizing from the device calibration first (free) to check that the floor is separable from zero at an affordable depth and shot count. If not, the experiment cannot decide.
- **P3 fit: high, the sharpest discriminator.** Add one first-layer and one last-layer derivative at each depth: 4 qubits, L = 1, 2, 4, 8, 12; 10 parameter sets x 2 parameters x 2 shifts x 5 depths = 200 circuits x 500 shots = 100,000 shots ≈ $43 Cepheus (two tasks), $146 Garnet. Halve the shots to ≈ $22 on Cepheus. For: first-layer shrink factor falls much faster with L than last-layer. Against: both shrink equally (global-depolarizing picture). Cannot establish the asymptotic Θ(1) claim. Free first look: split the stored 24 circuit-angle entries by layer (2 layers: weak).
- **P4 fit: medium.** The limit-set claim can be probed by the offset term in the cosine fits (rank 3 experiment): an offset away from the trace value that grows with folding indicates non-unital behaviour. Readout asymmetry also produces an offset and must be removed with calibration circuits.
- **P5 fit: medium.** Exactly an open experimental proposal, but it needs QAOA circuits plus randomized-measurement purity (many bases), so the circuit count is higher: e.g. 4-6 qubits, 4 depths x 10 parameter draws x ~20 random bases = 800 circuits x 100 shots = 80,000 shots ≈ $36 Cepheus. For: fitted gradient-variance decay rate matches fitted purity decay rate.
- **P6 fit: low.** The paper's own depth estimate is far out of reach at its quoted rate; hardware error rates are higher, but a shallow experiment would mostly be indistinguishable from depolarizing.
- **P7 fit: low to medium.** The same depth sweep with a data re-uploading circuit would expose frequency-dependent attenuation; separating amplitude damping from other noise is not controllable without pulse access.
- None of these can settle an asymptotic scaling claim at 4-10 qubits; they can only test whether the mechanism (uniform exponential shrink vs layer-dependent shrink/floor) is what the device does.

### Gaps
- No gradient-resolved, non-IBM test of NIBP or its non-unital exception was found; the search was not exhaustive.
- Related context not listed: Stilck França and García-Patrón give entropic limits on noisy optimization ([arXiv:2009.05532](https://arxiv.org/abs/2009.05532), abstract only); no small-scale test identified.

## Does hardware noise rotate gradients or only rescale them?

### Takeaway
Theory offers two clean pictures: global depolarizing and several Pauli placements leave optima (and gradient directions) fixed; non-unital noise breaks landscape symmetries and can create new minima. The existing data (norm shrink ≈ forward-pass shrink, cosine 0.79-0.94 on circuit angles vs 0.991 shot-only across all parameters) already bears on this and can be tested further for free.

### Cited Findings

**P8. Noise Resilience of Variational Quantum Compiling.** Sharma, Khatri, Cerezo, Coles. 2019 (v2 2020). arXiv:1908.04416 — [abs](https://arxiv.org/abs/1908.04416)
- Proves optimal parameter resilience for several noise models (readout, global depolarizing, certain Pauli placements); validated only on IBM's noisy simulator (14-qubit Melbourne model, 3-qubit targets). Abstract: "we speculate that this noise resilience may be a general phenomenon that applies to other VHQCAs"; Sec. VII.3: "It is therefore important for future work to attempt to show resilience beyond these noise models." — [full text](https://arxiv.org/html/1908.04416)
- Partly answered: a filtered citation search returned 6 works, including Gibbs et al. (hardware long-time simulations on Rigetti and IBM) and Chen et al. (noise-robust dynamics learning with experiment) — [OpenAlex W2968611999](https://openalex.org/W2968611999)

**P9. Non-trivial symmetries in quantum landscapes and their resilience to quantum noise.** Fontana, Cerezo, Arrasmith, Rungger, Coles. 2020. arXiv:2011.08763 — [abs](https://arxiv.org/abs/2011.08763)
- Symmetric degeneracies are "conserved under unital noise, non-unital channels can break these symmetries", lifting degeneracy and creating new local minima. Abstract only read; no gradient claim in the abstract — [abs](https://arxiv.org/abs/2011.08763)

### Inferences
- **P8 fit: high.** Smallest test: for each of 8 circuit parameters, measure an output expectation value (not the nonlinear loss, which is not sinusoidal) at 3 angles (fixes the sinusoid: amplitude, phase, offset) at CZ-folding levels 1, 3, 5 = 72 circuits x 500 shots = 36,000 shots ≈ $15.6 Cepheus / $52.5 Garnet. Use verbatim compilation so folds are not cancelled. For: amplitude shrinks with folding, phase (argmin) stays within shot error. Against: phase drifts systematically with folding (coherent/crosstalk rotation). This is for the classifier loss, not compiling costs, so it tests the "general phenomenon" speculation, not the theorems.
- **P9 fit: medium.** Choose two angle settings related by a known noiseless symmetry and compare their measured values (20-40 circuits x 1,000 shots, ≤ $17 Cepheus). For: symmetric points split by more than shot error, more so with folding. Readout asymmetry and qubit-to-qubit differences are confounders.
- **Free analysis (do first):** fit g_hw = s·g_exact + r for each device; test whether the residual r exceeds a shot-noise-only bootstrap, and whether it differs between readout-affected classical weights and circuit angles. A residual consistent with shot noise supports "rescale only"; a structured residual supports rotation. Note the comparison of 0.79/0.94 (24 angles) with 0.991 (54 parameters) is not like for like; recompute the shot-only cosine on the same 24 entries.

### Gaps
- No paper was found that explicitly poses "rotation vs rescaling of the hardware gradient" as an open hardware question with those words. The framing above is assembled from resilience and symmetry papers.
- P9's full text was not read.

## On-chip training claims: gradient reliability, pruning, sign-based updates

### Takeaway
QOC's central empirical premise (small gradients have larger relative errors and may have wrong sign) was shown on IBM devices only and can be checked on the stored Rigetti and IQM gradients at no cost.

### Cited Findings

**P10. QOC: Quantum On-Chip Training with Parameter Shift and Gradient Pruning.** H. Wang, Li, Gu, Ding, Pan, Han. 2022 (v3 2025). arXiv:2202.13239 — [abs](https://arxiv.org/abs/2202.13239)
- Claims "small gradients tend to have large relative variations or even wrong directions under quantum noises"; probabilistic pruning (default ratio 0.5) improves accuracy by up to 7%. Accuracy experiments on ibmq_jakarta, manila, santiago, lima at 1024 shots; ibmq_toronto for runtime only. No dedicated limitations section — [full text](https://arxiv.org/html/2202.13239)
- A filtered citation search (4 results) showed no cross-vendor replication of the gradient-error claim by title/abstract; the closest hardware-training follow-up is Mathur et al., with IonQ-affiliated authors, on scalable on-hardware QNN training ([arXiv:2606.03517](https://arxiv.org/pdf/2606.03517), not read beyond abstract) — [OpenAlex W4293261736](https://openalex.org/W4293261736)

Related hardware work (context, not an open question here): Faryad and Alomairy, "Training quantum neural networks one job at a time" (2026), trained on IBM ibm_fez at 6 and 8 qubits, batched parameter-shift beating SPSA in jobs used — [arXiv:2611.16365](https://arxiv.org/abs/2611.16365)

### Inferences
- **P10 fit: high (free).** Bin the 54 entries (and the 24 angles) by |exact gradient|; plot relative error and sign-agreement; compare against shot-noise-only simulator draws. Small entries having larger *relative* error is guaranteed by shot noise alone, so the real test is whether hardware error exceeds the shot-only prediction specifically for small entries, and whether it is multiplicative (scales with |g|) or additive. For QOC: excess hardware error relative to |g| concentrates in small entries. Against: excess error is mainly a uniform shrink proportional to |g|, which pruning by magnitude does nothing about.
- Training-accuracy claims (the 7% gain) are out of budget. One gradient per device is one draw of parameters: state the result as a single-point check.
- A second gradient at a mid-training point (small gradients) costs ≈ $5.15 Cepheus / $16.8 Garnet (57 circuits x 200 shots).

### Gaps
- Did not check the full citing list of QOC, only the filtered subset.

## Shot-frugal and single-shot gradient estimators

### Takeaway
The founding optimizer papers are simulation-only, but most do not name hardware tests as future work; they invite a replay on real counts more than pose open hardware questions.

### Cited Findings

**P11. Stochastic gradient descent for hybrid quantum-classical optimization.** Sweke, Wilde, Meyer, Schuld, Faehrmann, Meynard-Piganeau, Eisert. 2019 (Quantum 4, 314, 2020). arXiv:1910.01155 — [abs](https://arxiv.org/abs/1910.01155)
- Claims "even using single measurement outcomes for the estimation of expectation values is sufficient"; analysis includes a "simplified setting of noiseless devices"; some comparisons left "to future work" — [full text](https://arxiv.org/html/1910.01155)

**P12. An Adaptive Optimizer for Measurement-Frugal Variational Algorithms (iCANS).** Kübler, Arrasmith, Cincio, Coles. 2019 (v3 2020). arXiv:1909.09083 — [abs](https://arxiv.org/abs/1909.09083)
- Simulation only, including an IBM Melbourne noise model; the stated future direction is non-gradient methods, not hardware — [full text](https://arxiv.org/html/1909.09083)

**P13. Adaptive shot allocation for fast convergence in variational quantum algorithms (gCANS).** Gu, Lowe, Dub, Coles, Arrasmith. 2021. arXiv:2108.10434 — [abs](https://arxiv.org/abs/2108.10434)
- Numerical benchmarks only; no hardware tests reported and no future-work section seen — [full text](https://arxiv.org/html/2108.10434)

### Inferences
- **P11 fit: medium (free).** The estimator is unbiased for the *noisy* gradient, not the ideal one. Resample stored counts at 1, 5, 20, 200 shots and show mean ≈ full-count hardware gradient, with shot variance falling as 1/N while a fixed bias (the 0.83-0.90 norm shrink) remains. Cannot test convergence.
- **P12 and P13 fit: low to medium (free).** Run their per-parameter shot-allocation rule on measured per-parameter variances and compare gradient error against uniform allocation at equal total shots. Replaying 200-shot data caps allocations at 200 per circuit (resampling beyond that adds no information).

### Gaps
- No 2024-2026 shot-frugal gradient paper explicitly naming a hardware test as future work was verified. Candidate not opened: Ito, latency-aware shot allocation, arXiv:2302.04422.

## Error mitigation of gradients and trainability

### Takeaway
Whether error mitigation improves trainability is explicitly open and the key 2021/2024 paper has numerics only; a small equal-shot-budget comparison fits, but can only speak to resolvability at one point.

### Cited Findings

**P14. Can Error Mitigation Improve Trainability of Noisy Variational Quantum Algorithms?** S. Wang, Czarnik, Arrasmith, Cerezo, Cincio, Coles. 2021 (Quantum 8, 1287, 2024). arXiv:2109.01051 — [abs](https://arxiv.org/abs/2109.01051)
- "it is an open question as to whether or not EM can resolve large-scale trainability issues" (Sec. 1); broad classes of EM cannot resolve exponential concentration and some (virtual distillation) worsen resolvability; numerical evidence that Clifford Data Regression (CDR) can help — [full text](https://arxiv.org/html/2109.01051)
- Numerics are 5- and 8-qubit QAOA with IBM Ourense-derived noise; Discussion asks for "deeper future work" covering "state-of-the-art hardware implementations" — [full text](https://arxiv.org/html/2109.01051)

### Inferences
- **P14 fit: medium.** 4 qubits, 8 angle derivatives: raw (16 circuits) vs CDR (16 targets + ~10 near-Clifford training circuits each, ≈ 176 circuits) or zero-noise extrapolation (3 fold levels, 48 circuits), at equal total shots, e.g. 48,000 ≈ $20.7 Cepheus / $69.9 Garnet. For "EM helps": mitigated gradient has lower mean-squared error and higher sign accuracy than raw at equal shots. Against: variance amplification cancels the bias reduction. With a measured shrink of 0.57 on Cepheus there is a large bias to remove, so a positive result at 4 qubits is plausible and would not contradict the asymptotic no-go.
- Related: Wu et al. propose a modified cost function to counter noise-induced gradient vanishing ([arXiv:2111.13209](https://arxiv.org/abs/2111.13209), abstract only).

### Gaps
- Recent hardware tests of mitigated gradients were not systematically searched. A 2026 Phys. Rev. Research paper computes ZNE-corrected gradients ([doi 10.1103/klq1-5rwp](https://journals.aps.org/prresearch/pdf/10.1103/klq1-5rwp); seen only as a search snippet).

## Alternatives to parameter shift under noise (finite differences, SPSA, natural gradient)

### Takeaway
The clearest untested comparative claim is Teo's: tuned finite differences beat parameter shift below a critical shot number, with a noise-dependent range; it is simulation-only and maps directly onto a few dozen circuits.

### Cited Findings

**P15. Optimized numerical gradient and Hessian estimation for variational quantum algorithms.** Y. S. Teo. 2022. arXiv:2206.12643 — [abs](https://arxiv.org/abs/2206.12643)
- "there exists a critical sampling-copy number below which an optimized difference estimator gives a smaller average estimation error"; that number grows exponentially with qubit count. Analytics and Monte Carlo only — [full text](https://arxiv.org/html/2206.12643)

**P16. Robustness of optimized numerical estimation schemes for noisy variational quantum algorithms.** Y. S. Teo. 2023 (Phys. Rev. A 109, 012620). arXiv:2310.04740 — [abs](https://arxiv.org/abs/2310.04740)
- Under depolarizing CNOT noise (simulation), noiseless-tuned finite differences still win below a critical shot number; the range shrinks as error rate grows; a mitigated scaled parameter-shift estimator removes bias, finite differences stay "just as noisily biased" — [full text](https://arxiv.org/html/2310.04740)
- 11 works cite P15, none a hardware test by title — [OpenAlex W4366086631](https://openalex.org/W4366086631)

**P17. Quantum natural gradient generalised to noisy and non-unitary circuits.** Koczor, Benjamin. 2019 (v5 2022). arXiv:1912.08660 — [abs](https://arxiv.org/abs/1912.08660)
- Noise-aware (Hilbert-Schmidt) metric with bounded error under depolarizing noise; numerics only, up to about 6 qubits — [full text](https://arxiv.org/html/1912.08660)

**P18. Quantum Natural Gradient optimizer on noisy platforms: QAOA as a case study.** Dell'Anna, Gomez-Lurbe, Perez, Ercolessi. 2025 (Phys. Rev. A 112, 022612). arXiv:2502.20288 — [abs](https://arxiv.org/abs/2502.20288)
- With an ibm_sherbrooke noise model, "QNG offers no advantage over Vanilla Gradient Descent"; in Rydberg simulations it did. All simulation; future work includes adding shot noise — [full text](https://arxiv.org/html/2502.20288v2)

### Inferences
- **P15/P16 fit: high.** Same 8 parameters, estimators: parameter shift (±π/2) and central difference at 2 step sizes (48 circuits) x 1,000 shots = 48,000 shots ≈ $20.7 Cepheus / $69.9 Garnet; subsample counts to trace error vs shot number. For: tuned finite difference has lower MSE below some N and crossover moves down on the noisier device. Against: parameter shift wins at all N. Note for single-qubit rotation gates a finite difference is an exactly rescaled sinusoid difference, so much of this is predictable from simulation; the hardware adds only the real noise bias.
- **P17/P18 fit: low to medium.** One metric tensor for 4 qubits, 2 layers is tens of circuits (< $20 Cepheus) and could compare the hardware block-diagonal metric and natural-gradient direction with exact. It cannot test optimizer advantage, which needs a loop.

### Gaps
- SPSA vs parameter shift: the simulation study Wiedmann et al. ([arXiv:2305.00224](https://arxiv.org/html/2305.00224)) ran parameter shift only noiselessly, so it gives no noisy comparison; Guided-SPSA ([arXiv:2404.15751](https://arxiv.org/html/2404.15751)) is simulator-only in the sections read. Neither is listed: SPSA claims are about optimization trajectories, which are out of budget, and arXiv:2611.16365 already compared them on IBM hardware.
- Generalized shift rules (Wierichs et al., [arXiv:2107.12390](https://arxiv.org/html/2107.12390)) analyse shot cost assuming constant one-shot variance; no hardware-noise analysis seen and outlook not read, so not listed.

## Noise as regulariser or help with saddle points

### Takeaway
These claims concern optimization trajectories, which the budget excludes; only a single-point version is affordable.

### Cited Findings

**P19. Stochastic noise can be helpful for variational quantum algorithms.** Liu, Wilde, Mele, Jin, Jiang, Eisert. 2022 (v3 2025). arXiv:2210.06723 — [abs](https://arxiv.org/abs/2210.06723)
- Zero-mean noise helps escape strict saddles; one IBMQ_Jakarta run (4 qubits, 2 layers, 10,000 shots) as support. "One may also ask at this point what the “sweet spot” of the appropriate stochastic noise might possibly be." — [full text](https://arxiv.org/html/2210.06723)

**P20. Denoising Gradient Descent in Variational Quantum Algorithms.** Simon, Eble, Kowalski, Radons. 2024. arXiv:2403.03826 — [abs](https://arxiv.org/abs/2403.03826)
- Classical denoising of gradients at no extra circuit cost; only simulated backends; future work includes "thoroughly analyzing our algorithm for different types of noise channels" — [full text](https://arxiv.org/html/2403.03826)

### Inferences
- **P19 fit: low.** Demonstrating escape needs a training loop (tens to hundreds of gradients). A single-point variant (does the hardware gradient at a known saddle have a component along the escape direction larger than shot noise) costs one gradient but says little about the claim.
- **P20 fit: low.** The method uses optimization history; only the simulator trajectory is available, so a hardware test would be essentially a training loop.

### Gaps
- No 2024-2026 paper predicting a noise-regularisation effect testable from forward passes or one gradient at this scale was verified.
- Search limits for the whole note: the arXiv API returned HTTP 429, OpenAlex semantic search was unavailable, and citation checks were done only for P2, P5, P8, P10, P15, P17 and (filtered) P1. "Not yet answered on hardware" means "not found in these checks".
