# Noise models versus real superconducting processors: open questions a small cloud experiment could test (searched 2026-12-25)

> **About this note.** One of five literature notes behind the [arXiv scan of 2026-12-25](README.md). An AI research agent (Claude) wrote it while reading arXiv through a web tool that summarises pages and often cuts them short; "I" and "my" below are the agent's. Paper IDs, quotations and numbers were afterwards checked against the papers themselves, as listed under [How this was made and checked](README.md#how-this-was-made-and-checked). Fit ratings, proposed experiments, cost estimates and "not found" statements are the agent's judgment and were not reviewed. Budget remarks describe the first cap ($45, closed at $44.51); a separate $25 cap has applied since 2026-12-25 and no run is approved ([ROADMAP](../../ROADMAP.md), Phase 6).

Reading conventions for the whole file:
- "Paper says" items carry a source link. "Match / experiment / verdict rule" items are the researcher's own judgment and sit under Inferences.
- Quotes were extracted from arXiv HTML/abstract pages by a web tool that summarises. They were checked against the pages afterwards (see the note above).
- "Counts" = the stored raw counts (113 circuits, 22,200 shots per device, about 200 shots per circuit, 4 qubits).
- Cost arithmetic uses $0.000425/shot (Cepheus), $0.00145/shot (Garnet), $0.30/task. Any paid run needs the owner's approval (when this was written, about $0.49 was left under the $45 cap).

## Q1. Calibration versus what application circuits see

### Takeaway
Calibration-based models over-predicting hardware quality is already a published, partly quantified effect, including on IQM Garnet with a fitted two-qubit-error factor of 1.5 (the same as this project's Garnet factor). What I did not find is such a study on Rigetti Cepheus, or one that identifies the missing error source.

### Cited Findings

**P1. arXiv:2612.15947. Asif Mohammed Saad, "Calibration-Based Noisy Simulators versus Real Quantum Hardware Across Sessions" (2026). Closest prior work.**
- 12 circuits (GHZ, BV, Grover, QFT), 7 sessions over 5 weeks, ibm_marrakesh, ibm_kingston, IQM Garnet (2,048 shots on Garnet). Simulator overestimates Hellinger fidelity by 0.087, 0.114 and 0.085; the gap reaches about 0.30 and grows with two-qubit gate count (Spearman -0.73). — [abs](https://arxiv.org/abs/2612.15947), [full text](https://arxiv.org/html/2612.15947)
- Fitted scale factors (two-qubit gate error, readout error): kingston 3.0, 1.25; marrakesh 4.0, 0.75; Garnet 1.5, 1.0. Simulator is Qiskit Aer density matrix with depolarizing plus thermal relaxation and per-qubit readout error. Code and data: https://github.com/asif-saad/qbench — [full text](https://arxiv.org/html/2612.15947v1)
- Conjecture: "the noise model lacks error sources that grow with circuit depth" (crosstalk as an example), and "we did not test this." Limitation: "other processors, firmware or calibration procedures may behave differently." — [full text](https://arxiv.org/html/2612.15947)

**P2. arXiv:2611.14114. Hernández, Aseguinolaza, Aguirre, Gili, J. Hernández, Valverde, Ballarin Manso, Auzmendi, Pastor, García Bringas, Blázquez García, Peña, Sanz, "Cross-Platform Benchmarking of GHZ-State Generation in Quantum Processors via Cloud Services" (2026).**
- Nine processors including Cepheus, Garnet, Emerald, AQT IBEX Q1; median calibration data were weak predictors. — [abs](https://arxiv.org/abs/2611.14114)
- On superconducting devices (except one, Qmio) the per-qubit GHZ error is roughly 9 to 20 times the median two-qubit gate error; readout, idling, crosstalk and qubit selection are offered as likely causes. Future work: "repeat the measurements over time to quantify temporal variability" and "include readout-mitigated and verbatim-compiled variants to separate hardware from software effects." — [full text](https://arxiv.org/html/2611.14114) (first ~100k characters read)

**P3. arXiv:2303.14103. Ketterer and Wellens, "Characterizing crosstalk of superconducting transmon processors" (2023).**
- Simultaneous gates on neighbours produce correlated errors; RB-based chip-wide method and a crosstalk-aware noise model, validated on IBM hardware. Open question taken from abstract only (none stated there). — [abs](https://arxiv.org/abs/2303.14103)

**P4. arXiv:2502.06471. Montañez-Barrera, Michielsen, Bernal Neira, "Evaluating the performance of quantum processing units at large width and depth" (2025).**
- LR-QAOA on 24 processors including IQM Garnet and Rigetti Ankaa-2/3. Authors state the layered-gate error metric EPLG "does not consistently predict algorithmic performance, especially at scale." — [abs](https://arxiv.org/abs/2502.06471), [full text](https://arxiv.org/html/2502.06471)

**P5. arXiv:2503.05943. Merkel, Proctor, Ferracin, Hines, Barron, Govia, McKay, "When Clifford benchmarks are sufficient; estimating application performance with scalable proxy circuits" (2025).**
- Claim: for error models that admit Pauli-twirling noise tailoring, fidelities of generic circuits are well approximated by Clifford-only proxies; demonstrated in simulation and on IBM Heron. Taken from abstract only (HTML returned 404). — [abs](https://arxiv.org/abs/2503.05943)

Supporting (not from arXiv verification, search snippet only): a parameter study of IBM layer fidelity reports median isolated-RB error roughly 2x higher with an added delay and layered RB 3.9x higher than isolated — [arXiv HTML 2510.16915](https://arxiv.org/html/2510.16915v2). Abstract page not opened; do not count it as a verified list entry.

### Inferences
- P1, fit HIGH. This project has what P1 asks for: another processor family (Rigetti), gate-model native compilation, and raw counts. Smallest test: free re-analysis, scaling only the cz error and only the readout error of the existing model, separately and jointly, per device, to see whether a two-parameter P1-style fit transfers from forward circuits to held-out gradient circuits and from the first Cepheus session to the second. For P1: Garnet cz factor near 1.5 with a held-out error reduction near half. Against: this project's factor is on all gate errors and leaves a structured remainder, or factors do not transfer. Caveat: 8 cz per circuit cannot test the depth-growth conjecture. A depth ladder (1 to 8 layers, 8 depths x 4 parameter sets = 32 circuits x 500 shots: about $7.10 Cepheus, $23.50 Garnet) could.
- "Factor 1.5-2" is quantified in one recent study for one of this project's devices (Garnet 1.5), and IBM factors there are 3-4. It is not a universal constant, and the parameterisations differ (P1 scales cz and readout; this project scaled gate errors).
- P2, fit MEDIUM. GHZ circuits at 4 qubits are cheap (3 circuit types x 1,000 shots, well under $5) and would add a time series, but GHZ fidelity is not what the stored data measure.
- P3, fit LOW to MEDIUM. A simultaneous-versus-isolated test on 4 qubits (a few dozen circuits) could show whether idle spectators or parallel cz matter; without the compiled schedule's timing, attribution stays weak.
- P4, fit LOW. Scale mismatch (up to 156 qubits). This project's data only illustrate the point at 4 qubits.
- P5, fit MEDIUM-LOW. Test: run Clifford proxies of the 4-qubit, 2-layer circuit (snap angles to multiples of pi/2), 20 proxies x 500 shots (about $4.55 Cepheus, $14.80 Garnet), and compare proxy shrink with the generic-circuit shrink already measured (0.567, 0.833). Agreement supports the claim; a gap larger than the spread suggests errors that twirling assumptions miss. Confounds: no twirling was applied, and the new runs are days apart from the old ones (drift).

### Gaps
- Found no study quantifying a calibration-to-application factor on Cepheus-1-108Q. This is "not found", not "does not exist": the arXiv API returned HTTP 429, and OpenAlex semantic search was mostly unavailable (503).
- P2 and P4 full texts only partly read.

## Q2. Global depolarizing / white-noise approximation

### Takeaway
This is the best free match: several papers make quantitative predictions under global depolarizing noise that are unproven or simulation-only for shallow structured circuits, and 113 circuits of counts can test them. The newest hardware test I found (IBM only) reports agreement in one respect and a failure of a calibration model in another.

### Cited Findings

**P6. arXiv:2611.10529. Sanim Yousuf Fahim and Mohammad Arif Hossain, "Beyond the Mean Gap: What Transferred-Angle QAOA Retains on a Superconducting Processor" (2026).**
- Proposition: under global depolarizing with weight f, mean-gap retention equals f, and "the floor-corrected retention of every set with πideal≠u, the optimum included, also equals f." — [full text](https://arxiv.org/html/2611.10529)
- On ibm_marrakesh, 12-qubit circuits kept 29-46% of the mean-gap improvement but only 5-15% of optimum probability; a device-matched noise model overestimated optimum retention five- to eightfold. — [abs](https://arxiv.org/abs/2611.10529)
- "All executions used ibm_marrakesh"; "Identifying the responsible error processes, for example crosstalk or coherent errors that the snapshot model omits, was outside the scope." — [full text](https://arxiv.org/html/2611.10529)

**P7. arXiv:2302.00881. Jonathan Foldager and Bálint Koczor, "Can shallow quantum circuits scramble local noise into global white noise?" (2023; J. Phys. A).**
- "white noise is in certain cases a bad approximation" (abstract); for the Hamiltonian variational ansatz at VQE parameters "the errors do not get scrambled into white noise" (discussion). Simulation only (QuEST), local depolarizing noise assumed. — [full text](https://arxiv.org/html/2302.00881)
- Citing works: 23 listed by OpenAlex; titles show no hardware test of the claim (titles only were screened). — [citations](https://api.openalex.org/?oql=get%20works%20citing%20(W4388483788)%2C%20newest%20first)

**P8. arXiv:2111.14907. Alexander M. Dalzell, Nicholas Hunter-Jones, Fernando G. S. L. Brandão, "Random quantum circuits transform local noise into global white noise" (2021; Commun. Math. Phys. 2024).**
- Proven for random circuits with anticoncentration (size of order n log n) and incoherent noise; under rotation (coherent) noise the output "will not converge to uniform." The inferred noise strength can be "compared to the noise strength estimated when testing each circuit component individually" as a verification check. Correlated errors: "we leave that for future work." — [full text](https://arxiv.org/html/2111.14907) (first ~half read)

**P9. arXiv:2112.06255. Dayue Qin, Yanzhu Chen, Ying Li, "Error statistics and scalability of quantum error mitigation formulas" (2021, rev. 2023; npj QI).**
- Claim: mitigated error grows roughly as the square root of gate count rather than linearly; "remains unclear whether error mitigation will be effective in quantum circuits with tens to hundreds of qubits." — [abs](https://arxiv.org/abs/2112.06255)
- Search snippet from the paper: "The global depolarising model with circuit-dependent fluctuation is an effective phenomenological-error model." Full PDF exceeded the fetch size limit; hardware status not checked. — [PDF](https://arxiv.org/pdf/2112.06255)

**P10. arXiv:2101.01690. Vovrosh, Khosla, Greenaway, Self, Kim, Knolle, "Simple Mitigation of Global Depolarizing Errors in Quantum Simulations" (2021; PRE).**
- The protocol "leads to large improvements in results if the global errors are well described by depolarization"; demonstrated on IBM. Taken from abstract only. — [abs](https://arxiv.org/abs/2101.01690)

**P11. arXiv:2103.08591. Urbanek, Nachman, Pascuzzi, He, Bauer, de Jong, "Mitigating depolarizing noise on quantum computers with noise-estimation circuits" (2021; PRL).**
- Depolarizing often describes average noise well in large circuits; rate estimated with a noise-estimation circuit, then corrected. Taken from abstract only. — [abs](https://arxiv.org/abs/2103.08591)

**P12. arXiv:2508.17513. Alexander X. Miller and Micheline B. Soley, "Universal Quantum Error Mitigation via Random Inverse Depolarizing Approximation" (2025).**
- Random estimation circuits give the global depolarizing probability, "as little as a single estimation circuit"; "outperforms key benchmarks" in numerical tests only (Qiskit, IBM-Kingston-derived noise). No hardware run. — [full text](https://arxiv.org/html/2508.17513) (first ~100k of 151k characters)

**P13. arXiv:2007.14384. Wang, Fontana, Cerezo, Sharma, Sone, Cincio, Coles, "Noise-induced barren plateaus in variational quantum algorithms" (2020; Nat. Commun.).**
- Under local Pauli noise, gradients are bounded by a factor decaying exponentially in layers; readout noise contributes (q_M)^w for Pauli weight w. Hardware demonstration on IBM ibmq_montreal. Future work: "extending our results to more general (e.g., non-unital) noise models." — [full text](https://arxiv.org/html/2007.14384) (first ~100k characters). Later work on non-unital noise exists in this area but I did not check it, so treat that future-work item as possibly closed.

### Inferences
- P6, fit HIGH, $0. For each stored circuit, define sets from the ideal distribution (top outcome, top 4, bottom 4), compute floor-corrected retention of each, pool per device, and compare with the retention of the expectation values. For global depolarizing: all equal within bootstrap error. Against: top-set retention significantly below expectation retention, as on IBM. Caveats: VQC circuits are not QAOA; 4 qubits with a flat-ish ideal distribution gives less contrast than 12 qubits.
- P7, fit HIGH for free analysis. (a) For the 113 circuits, fit one f per circuit and per device to q = f p_ideal + (1-f)/16; test goodness of fit against a parametric bootstrap, and compare held-out likelihood against the local calibration and scaled models. (b) Simulate the eigenvalue-uniformity and commutator metrics on the same circuits to see whether F-K predict white noise here. For F-K's caution: a global model is rejected, or loses to a local model on held-out counts. For white noise: it fits as well as anything. Counts only see the diagonal of the density matrix, so the commutator claim cannot be tested directly.
- Power estimate (mine, approximate): pooled chi-square over 113 circuits x 15 degrees of freedom (standard deviation about 58) detects an average chi-square divergence from the model of roughly 0.005 at 2 sigma. Small expected counts make bootstrap necessary. A single circuit at 200 shots has an expected sampling-only total variation distance of about 0.1, so per-circuit verdicts are not meaningful.
- P8, fit MEDIUM. The circuits are neither random nor large, so a misfit does not contradict the theorem. The usable part is the proposed check: inferred total error versus the component-calibration product, which this project has already found discrepant.
- P9, fit MEDIUM-HIGH, $0. Measure the spread of per-circuit f across 113 circuits beyond shot noise. Excess spread supports "circuit-dependent fluctuation" and bounds what rescaling can achieve. Per-circuit f has a standard error of roughly 0.07/|ideal <Z>|, so only spreads above about 0.1 will be resolved. The square-root-in-gate-count scaling cannot be tested with one circuit size.
- P10/P11, fit MEDIUM. Fit f on a subset (or on an estimation circuit with the same structure) and check whether rescaling recovers the others. Re-analysis is free; true noise-estimation circuits (same cz skeleton, identity-like angles) need about 8 circuits x 1,000 shots (about $3.70 Cepheus, $11.90 Garnet). Success: residual bias consistent with zero on held-out circuits.
- P12, fit MEDIUM. A first hardware test of RIDA on these vendors is cheap (tens of circuits), and "no hardware run" is explicit. Weakness: it is one of many mitigation proposals and a single small test shows little.
- P13, fit MEDIUM-LOW. This project's gradient shrink matching the expectation shrink is consistent with a Pauli/global-noise picture at one depth; it says nothing about the exponential depth scaling without a depth ladder.
- None of this is new physics: a 4-qubit goodness-of-fit is a small data point. Its value is that raw counts on two vendors with compiled circuits are available.

### Gaps
- No paper found that tests P7's predictions on hardware. Citing lists were screened by title only, and only the newest 40 of 147 works citing P8 were seen ([list](https://api.openalex.org/?oql=get%20works%20citing%20(W3215183963)%2C%20newest%20first)).
- Citing papers were not checked for P9-P13.

## Q3. State-dependent, correlated and transient errors (the "1111" outcome)

### Takeaway
There is published evidence of state-dependent readout errors in which a qubit's error depends on its neighbours' states, which is the closest signature to the 1111 observation; a 16-basis-state experiment costing under $4 on Cepheus would test it directly. Nothing found explains a transient version that appears on one day and not 11 hours later.

### Cited Findings

**P14. arXiv:2312.14139. Hashim, Carignan-Dugas, Chen, Jünger, Fruitwala, Xu, Huang, Wallman, Siddiqi, "Quasi-Probabilistic Readout Correction of Mid-Circuit Measurements for Adaptive Feedback via Measurement Randomized Compiling" (2023).**
- On an 8-transmon research chip, preparing |011> or |111> gave about 11% errors (to |010> and |110>) on three qubits, inconsistent with independent bit flips, attributed partly to readout crosstalk between closely spaced resonators. Measurement randomized compiling symmetrised the errors. — [full text](https://arxiv.org/html/2312.14139)
- Note the direction: there a 1 is misread as 0 conditional on neighbours; this project saw 0 read as 1. [Later check, 2026-12-25: confirmed in the caption of the paper's Fig. 1b.]

**P15. arXiv:2101.02331. Maciejewski, Baccari, Zimborás, Oszmaniec, "Modeling and mitigation of cross-talk effects in readout noise with applications to the Quantum Approximate Optimization Algorithm" (2021; Quantum).**
- Correlated readout model characterised by diagonal detector overlapping tomography; tested on 15 IBM and 23 Rigetti qubits; correlations did not match the physical layout. Taken from abstract only; the abstract states no explicit open problem. — [abs](https://arxiv.org/abs/2101.02331)

**P16. arXiv:2503.24276. Aasen, Di Giovanni, Rotzinger, Ustinov, Gärttner, "Mitigation of correlated readout errors without randomized measurements" (2025).**
- Correlations typically limited to small groups such as qubits sharing a readout line; 4-transmon experiment. Future work: apply "to large-scale experimental setups." — [full text](https://arxiv.org/html/2503.24276) (first ~100k of 120k characters)

**P17. arXiv:2105.09472. Samudra Dasgupta and Travis S. Humble, "Stability of Noisy Quantum Computing Devices" (2021).**
- Frames device stability through time-varying noise characteristics; notes the problem of results not being reproducible "across either time or other devices"; no explicit call for user data found. — [full text](https://arxiv.org/html/2105.09472)

**P18. arXiv:2307.05381. Dasgupta and Humble, "Reliable Devices Yield Stable Quantum Computations" (2023).**
- Bound: keeping an expectation-value change below a tolerance limits the Hellinger distance between device-metric distributions at two times. Evaluated with IBM washington calibration data (Jan 2022 to Apr 2023). No explicit future-work section. — [full text](https://arxiv.org/html/2307.05381)

### Inferences
- P14, fit HIGH for the anomaly. Smallest experiment: all 16 computational basis states on the same four physical qubits as the anomalous call, 500 shots each, one program set (8,000 shots: about $3.70 Cepheus, $11.90 Garnet). For readout crosstalk: P(qubit k reads 1 | prepared 0, other three 1) far above P(reads 1 | others 0), at anything like 12-21%. Against: conditional rates match single-qubit calibration. A null cannot exclude a transient, and the qubits may have been recalibrated since. Add a repeat of one of the original three circuits in the same task, so that "anomaly present but basis states clean" can be told apart from "anomaly gone."
- Free check first: in the stored counts of the first Cepheus call, compare P(1110-type pattern) and P(1111) for the flipped qubit across all circuits against the ideal; a conditional-flip model with one rate should explain all four circuits, including the fourth that did not show it.
- P15, fit MEDIUM. Same experiment serves: 16 states is complete detector tomography for 4 qubits. The paper used Rigetti hardware of an earlier generation, so this is a generational comparison, not a first test.
- P16, fit LOW. The open item is scaling up; 4 qubits add nothing there.
- P17/P18, fit MEDIUM-LOW. P18's bound can be checked against the two Cepheus sessions using stored calibration snapshots (free), but two time points on different qubits cannot validate a stability bound. A weekly repeat of 4 fixed circuits x 500 shots (about $1.15 per session on Cepheus) would start to.
- Mechanisms I would not pursue with this budget: cosmic-ray/quasiparticle bursts and TLS. A burst within one 100-shot circuit cannot be distinguished from anything else without shot timestamps.

### Gaps
- Found no paper reporting an intermittent, state-conditional 0-to-1 flip on a cloud Rigetti device, and none requesting field reports from cloud users.
- Measurement-induced state transitions, leakage and TLS literature was not searched in depth.
- Citing works for P14-P18 were not checked.

## Q4. Device-specific characterisation (Cepheus, Ankaa, Garnet, Emerald)

### Takeaway
2026 has many cloud benchmarking preprints covering these devices, but they mostly report scores and compilation effects, not testable noise-model conjectures.

### Cited Findings
- P2 (above) covers Cepheus, Garnet and Emerald and finds median calibration weakly predictive. — [abs](https://arxiv.org/abs/2611.14114)
- **P19. arXiv:2612.08831. Moon-Seok Kim, Yongjin Yeom, Wonmin Son, "Experimental evaluation of quantum physically unclonable functions on cloud-accessible quantum processors" (2026).** Runs on Garnet, Emerald, Cepheus and others; builds no device noise model; compares with noiseless simulation. — [full text](https://arxiv.org/html/2612.08831)
- arXiv:2610.21714. Peltonen, Stirbu, Mikkonen, "Realization Divergence in Multi-Provider Quantum Computing: A Pre-Registered Study of What Survives Measurement" (2026). Braket study on Emerald, Garnet, Cepheus, Forte-1; does not attribute divergence to noise mechanisms; reports compilation and scheduling pitfalls. Future-work section not reached. — [full text](https://arxiv.org/html/2610.21714)

### Inferences
- P19, fit LOW (no noise-model question). 2610.21714, fit LOW for this subtopic; possibly relevant to a compilation/reproducibility subtopic.

### Gaps
- Nothing found on noise modelling specific to Cepheus. No IQM- or Rigetti-authored technical paper on current devices was located or searched in depth.

## Q5. Cheap mitigation resting on these models

### Takeaway
Rescaling, Clifford data regression and gate-folding ZNE were established largely on IBM hardware; a test on Cepheus and Garnet is affordable but is replication on new hardware, not the resolution of a stated conjecture.

### Cited Findings
- **P20. arXiv:2005.10189. Czarnik, Arrasmith, Coles, Cincio, "Error mitigation with Clifford quantum-circuit data" (2020; Quantum).** Linear fit on near-Clifford training data; about tenfold error reduction on a 16-qubit IBMQ problem and 64-qubit simulation. Taken from abstract only. — [abs](https://arxiv.org/abs/2005.10189)
- **P21. arXiv:2005.10921. Giurgica-Tiron, Hindy, LaRose, Mari, Zeng, "Digital zero noise extrapolation for quantum error mitigation" (2020).** Folding gives E(λ) = a + b·p^λ, "valid only for depolarizing noise and for odd scaling factors"; folding may fail to amplify coherent errors and does not scale SPAM; hardware example on IBMQ London. — [full text](https://arxiv.org/html/2005.10921)
- Vovrosh (P10), Urbanek (P11), RIDA (P12) listed under Q2. A 2026 option-pricing preprint already applied readout-matrix mitigation on Rigetti Ankaa-3 among four devices (search snippet; abstract page not opened). — [PDF](https://arxiv.org/pdf/2604.19832)

### Inferences
- P21, fit MEDIUM. Fold cz only (native verbatim circuits, so the compiler cannot cancel folds) at λ = 1, 3, 5 for 8 circuits = 24 circuits x 500 shots (about $5.40 Cepheus, $17.70 Garnet). For: E(λ) is a single exponential and extrapolates to ideal within error. Against: non-exponential decay or a biased zero-noise value, which would point to coherent errors.
- P20, fit MEDIUM-LOW. 30 near-Clifford training plus 10 target circuits x 500 shots (about $8.80 Cepheus, $29.30 Garnet). For: held-out bias falls several-fold and beats single-factor rescaling. A free pre-test fits the linear map on a subset of the stored circuits (not Clifford, so only a test of the linearity assumption).
- "Untested on these vendors" is not something I verified for either method; do not claim novelty.

### Gaps
- No systematic search for existing CDR or ZNE runs on Cepheus or Garnet (one search, nothing found). Citing works not checked.

## Q6. Learning noise models from application data (transfer across circuits, qubits, days)

### Takeaway
This is the most open and most timely area: two late-2026 works say outright that hardware behaviour or multi-day transfer is untested, and this project's counts from two vendors could serve as a small external test at no cost.

### Cited Findings

**P22. arXiv:2612.06305. Ryo Sakai and Yu Yamashiro, "Multi-circuit learning of a differentiable noise model and its identifiability from Fisher information" (Dec 2026).**
- A single circuit's output "leaves such a model underdetermined"; multi-circuit learning tested on Google's Quantum Virtual Machine at 10 and 16 qubits; underestimates readout errors and idle relaxation at 16. — [abs](https://arxiv.org/abs/2612.06305)
- "The test on the QVM leaves open how the approach fares on hardware." The model's assumptions: "hardware may violate each of them, and the Fisher analysis does not test them." — [full text](https://arxiv.org/html/2612.06305)

**P23. arXiv:2604.20804. Sakai and Yamashiro, "Quantum hardware noise learning via differentiable Kraus representation on tensor networks" (2026).**
- Learned from one circuit on ibm_fez (16,384 shots), transferred to other circuits on the same device; channels "purely Markovian and time-independent by construction"; no tests across sessions or devices. — [full text](https://arxiv.org/html/2604.20804)

**P24. arXiv:2509.12933. Ji, Roth, Kreplin, Polian, Wilhelm, "Data-Efficient Quantum Noise Modeling via Machine Learning" (2025, v3 2026).**
- Fits a parameterised model to output distributions on IBM devices; up to 65% fidelity improvement over device-property models. Limitations: static parameters "cannot account for the subsequent temporal evolution of the physical device"; pairwise readout correlations only; leakage excluded; other qubit modalities are "essential future work." — [full text](https://arxiv.org/html/2509.12933)

### Inferences
- P22, fit HIGH, $0 if their code or a re-implementation is used. A 4-qubit model can be fitted with an ordinary density-matrix simulator: fit a few-parameter model (cz depolarizing, cz coherent ZZ/ZX angle, per-qubit readout and 1q error) on forward circuits, predict gradient circuits, the other session, and compare with the calibration and scaled models by held-out log-likelihood. For: learned model beats scaled calibration on held-out circuits and recovers physically sensible values. Against: it does no better, or parameters are unidentifiable (their Fisher analysis can be run for free). The identifiability caveat matters: 113 circuits share one template.
- P23/P24, fit MEDIUM to HIGH on transfer across days and vendors: fit on Cepheus session 1, predict session 2 (different qubits, 11 hours later). Success: a model learned from data beats that session's own calibration snapshot. This confounds qubit change and time, so it cannot say which caused a failure.
- A sharp, cheap follow-up: rerun a fixed 20-circuit subset on the same qubits weeks later (4,000 shots: about $2.00 Cepheus, $6.10 Garnet) to measure transfer over days with qubits held fixed.
- What the data cannot do overall: 22,200 shots, one circuit family, 4 qubits and two days cannot characterise either device, separate crosstalk from other two-qubit errors reliably, or support claims about depth scaling.

### Gaps
- Code availability for P22-P24 was not checked.
- No study found that tests multi-day transfer of a data-learned noise model on Rigetti or IQM; search coverage was limited (arXiv API rate-limited, OpenAlex semantic search largely unavailable).
- Recommended order (my judgment): free re-analyses for P6, P7/P9, P22 and P1; then one Cepheus program set for the basis-state test (P14/P15, about $3.70); then a depth ladder for P1 if budget allows.
