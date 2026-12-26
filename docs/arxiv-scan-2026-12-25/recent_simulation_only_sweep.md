# Recency sweep: 2025-2026 arXiv work that leaves small-circuit hardware validation open

> **About this note.** One of five literature notes behind the [arXiv scan of 2026-12-25](README.md). An AI research agent (Claude) wrote it while reading arXiv through a web tool that summarises pages and often cuts them short; "I" and "my" below are the agent's. Paper IDs, quotations and numbers were afterwards checked against the papers themselves, as listed under [How this was made and checked](README.md#how-this-was-made-and-checked). Fit ratings, proposed experiments, cost estimates and "not found" statements are the agent's judgment and were not reviewed. Budget remarks describe the first cap ($45, closed at $44.51); a separate $25 cap has applied since 2026-12-25 and no run is approved ([ROADMAP](../../ROADMAP.md), Phase 6).

Sweep date 2026-12-25. Conventions used throughout:

- **Verified**: ID, title, authors and first-submission date were read from the arXiv abstract page's metadata. Quotes were matched against the arXiv HTML full text unless marked otherwise.
- **Paper says** is taken from the paper. **Match** is my judgment, including all circuit counts and costs marked "est."
- Cost model (given): Cepheus $0.30/task + $0.000425/shot; Garnet $0.30/task + $0.00145/shot; up to 100 circuits per task. Example, 100 circuits x 500 shots: about $22 on Cepheus, $73 on Garnet, $95 for both.
- Fit ratings are mine: **high** = small inference-only batch, a number that could change a reader's belief; **medium** = feasible but weaker claim, missing artefacts, or deeper circuits; **low** = feasible but uninformative, or poorly matched.

## Which 2025-2026 small variational, kernel, reservoir and encoding papers are simulation-only and leave device tests open?

### Takeaway
The best fresh fits are a 4-qubit land-cover classifier/kernel (2604.26675), a 7-qubit reservoir forecaster (2606.12806) and an 8-qubit breast-cancer kernel study (2611.32942). Many other simulation-only application papers lose to classical baselines, so a hardware number would change little.

### Cited Findings

**1. arXiv:2604.26675** — "Parameterized Quantum Circuits as Feature Maps: Representation Quality and Readout Effects in Multispectral Land-Cover Classification". Komini, Mandilara, Maragkopoulos, Syvridis. Submitted 2026-04-29 (v2 read). [abs](https://arxiv.org/abs/2604.26675)
- Claim: a 4-qubit data re-uploading VQC with linear readout does not beat RBF-SVM, but reusing the same trained circuit as a fidelity kernel improves significantly on the linear readout; classical SVMs stay stronger. — [full text](https://arxiv.org/html/2604.26675)
- Open statement (Sec. IV-F): "All reported quantum simulations are exact noiseless state-vector simulations executed on CPU hardware." Scope section: "They do not imply that the same protocol can be executed on current hardware with comparable performance." — [full text](https://arxiv.org/html/2604.26675)
- Size: 4 qubits, L=10, 35 CNOT (alternating layout; 40 for ring). The inversion-test kernel is about 70 logical CNOTs before routing. — [full text](https://arxiv.org/html/2604.26675)
- Match: **high** for the VQC readout, medium for the kernel. Smallest test (est.): one class pair, 40 test inputs, Z-basis readout = 40 circuits x 1,000 shots (about $17 Cepheus), plus 60 kernel circuits against a few support vectors. Counts for: kernel-readout accuracy still exceeds linear-readout accuracy on device. Against: ranking reverses because the kernel circuit is twice as deep. Need: retraining their model (I found no code link); 70 CNOTs is above "a few dozen".

**2. arXiv:2606.12806** — "Quantum Reservoir Computing for Short-Term Power Load Forecasting in Resource-Constrained Energy Systems". Od, Pathak, Innan, Shafique. Submitted 2026-06-11. [abs](https://arxiv.org/abs/2606.12806)
- Claim: fixed reservoir + Elastic Net readout; 6-bit readout keeps full-precision accuracy; "the trained readout transfers to noisy reservoir states without retraining" (noise from IBM FakeTorino / FakeMarrakesh). — [full text](https://arxiv.org/html/2606.12806)
- Open statement (Sec. V): "motivate future work on peak aware readout designs, automated bit width selection, and end-to-end evaluation on physical quantum processors as the hardware matures." — [full text](https://arxiv.org/html/2606.12806)
- Size: 7 qubits, brickwork CNOT-RZ-CNOT blocks, L = 3-4; hardware-noise check used a 50-sample test slice at 1,024 shots. — [full text](https://arxiv.org/html/2606.12806)
- Match: **high**. Est. 18-24 CNOT, 50 circuits (more if several measurement bases; I did not confirm the observable set) x 1,024 shots, about $22 Cepheus / $75 Garnet. Counts for: error with ideal-trained readout stays close to the fake-backend figure. Against: large degradation or a need to retrain the readout. Weakness: the paper runs no classical baseline under its own protocol, so only the transfer claim is testable, not usefulness.

**3. arXiv:2611.32942** — "Feature-map architecture, kernel concentration and benchmarking practice for quantum kernels on breast cancer data". Saad, Toufah, El Hafidi. Submitted 2026-11-24. [abs](https://arxiv.org/abs/2611.32942)
- Claim: architecture acts mainly through kernel concentration (mean kernel entry over the 2^-8 Haar floor correlates with AUC, rho = +0.88 to +0.92); best quantum kernel is level with tuned RBF-SVM. — [abs](https://arxiv.org/abs/2611.32942)
- Open statement: "Every quantum result reported here is an exact classical statevector simulation on 8 qubits, and no quantum hardware was used." Limitations: "Hardware runs and larger qubit numbers are the next step." — [full text](https://arxiv.org/html/2611.32942)
- Size: 8 qubits; per repetition chain ZZ map 14 CNOT, all-to-all 56; angle encoding has none. Code, splits and results on [Zenodo](https://doi.org/10.5281/zenodo.25571941). — [full text](https://arxiv.org/html/2611.32942)
- Match: **high** (artefacts released, noise-free references explicit). Smallest test (est.): 100 kernel entries for chain at 1 repetition (28 CNOT per compute-uncompute circuit) at 1,000 shots, about $43 Cepheus. Counts for: device entries track exact values well enough to preserve the concentration ordering and SVM predictions. Against: noise floors or reorders entries. A full test AUC needs far more circuits; only a subsample is affordable.

**4. arXiv:2608.27333** — "Evaluating Quantum Kernel Methods for Track-Based Classification in High-Energy Physics". Billias, Chrisochoides. Submitted 2026-08-27. [abs](https://arxiv.org/abs/2608.27333)
- Claim: under FakeMumbaiV2 noise AUC falls from 0.9985 to 0.9671 and recall stays 99.51%. — [full text](https://arxiv.org/html/2608.27333)
- Open statement (Discussion): "We regard evaluation on physical quantum hardware — as opposed to simulated noise models — as the most important open validation step for this work, and we plan to pursue direct hardware execution ... as future work." — [full text](https://arxiv.org/html/2608.27333)
- Size: 6 qubits; compute-uncompute circuit depth 58 with 58 CX. Data come from Jefferson Lab (availability not confirmed by me). — [full text](https://arxiv.org/html/2608.27333)
- Match: **medium**. Explicit and quantitative, but 58 CX is deep for the budget, the data may be unavailable, the authors may be doing it themselves ("we plan to"), and classical ERT already beats the ideal kernel on accuracy and F1.

**5. arXiv:2512.12512** — "A Comparative Study of Encoding Strategies for Quantum Convolutional Neural Networks". Xingyun Feng. Submitted 2025-12-14. [abs](https://arxiv.org/abs/2512.12512)
- Claim: encoding choice drives QCNN performance under depolarizing noise; angle vs hybrid trade-offs depend on regime. — [full text](https://arxiv.org/html/2512.12512)
- Open statement (Sec. VI): applying the framework "to additional datasets or real quantum hardware, with more realistic noise and calibration models, would test whether the observed Angle–Hybrid trade-offs persist beyond simulation." — [full text](https://arxiv.org/html/2512.12512)
- Size: angle encoding of a k x k image needs k^2 qubits (16 at 4x4); amplitude needs log2(d). Two-qubit counts not reported. — [full text](https://arxiv.org/html/2512.12512)
- Match: **medium-low**. Encoding comparison fits this project's pattern, but 16 qubits is near the limit, amplitude state preparation costs depth the paper explicitly abstracted away, and I found no code link.

**6. arXiv:2607.16358** — "A Quantum-Classical Hybrid Framework for Multivariate Time-Series Forecasting Complexity-Fidelity Trade-offs and Limitations". Chakraborty, Heintz. Submitted 2026-07-17. [abs](https://arxiv.org/abs/2607.16358)
- Claim: trainable VQF-F has best average error; fixed-reservoir QRC-F is more stable under noise. 6 qubits, depth 2, statevector only. — [full text](https://arxiv.org/html/2607.16358)
- Open statement: "Real-device execution would further introduce decoherence, gate noise, and measurement errors that are absent in simulation, potentially eroding the performance margins reported here." — [full text](https://arxiv.org/html/2607.16358)
- Match: **medium-low**. A VQF-F vs QRC-F stability comparison is shallow and cheap, but the authors concede the framework does not beat all classical methods and reproduction needs retraining.

**7. arXiv:2504.10542** — "An Efficient Quantum Classifier Based on Hamiltonian Representations". Tiblias, Schroeder, Zhang, Gachechiladze, Gurevych. Submitted 2025-04-13. [abs](https://arxiv.org/abs/2504.10542)
- Claim: Hamiltonian classifier avoids data-encoding circuits, O(log d) qubits, competitive with baselines; the SIM variant measures p Pauli strings. 9-10 qubits. — [full text](https://arxiv.org/html/2504.10542)
- Open statement (Limitations): "Noisy simulations and real hardware implementation fall outside the scope of this work, as the current model was not designed with noise resilience in mind." — [full text](https://arxiv.org/html/2504.10542)
- Match: **medium-low**. Data enter through observables, so an inference test is a set of expectation values on one shallow state (cheap after commuting-group batching), a neat contrast with encoding-based models. But the best SIM setups used 1,000 Pauli strings, and measurement cost, not noise, dominates.

**8. arXiv:2610.15998** — "A 4-Qubit Variational Quantum Classifier for Sequence-Specific Classification of DNMT3A and DNMT3B Flanking Methylation Preferences". Isik, Moinuddin, Gowher, Kais. Submitted 2026-10-12. [abs](https://arxiv.org/abs/2610.15998)
- Open statement: "Further studies will assess circuit behavior under device-noise models and physical quantum execution." — [full text](https://arxiv.org/html/2610.15998)
- Size: 4 qubits, 2 layers, 8 CNOT (this project's exact circuit class). — [abs](https://arxiv.org/abs/2610.15998)
- VQC ROC-AUC 0.661 vs RBF-SVM 0.856 and random forest 0.896. — [full text](https://arxiv.org/html/2610.15998)
- Match: **low** despite a perfect size match: the model is far below classical baselines, so a device number is uninformative.

**9. arXiv:2601.18710** — "Analyzing Images of Blood Cells with Quantum Machine Learning Methods: Equilibrium Propagation and Variational Quantum Circuits to Detect Acute Myeloid Leukemia". Bano, Liebovitch. Submitted 2026-01-26. [abs](https://arxiv.org/abs/2601.18710)
- Open statement (Sec. V-D): "VQC uses ideal statevector simulation—real hardware would exhibit shot noise, gate errors, and decoherence degrading accuracy". Future work lists shot-based sampling and zero-noise extrapolation; Sec. V-C says the 4-qubit design "enables near-term hardware validation". — [full text](https://arxiv.org/html/2601.18710)
- Size: 4 qubits, ZZFeatureMap + RealAmplitudes 2 layers, 8 parameters; VQC 83% vs CNN 98.4%. — [full text](https://arxiv.org/html/2601.18710)
- Match: **low** (cheap, but the classical baseline dominates).

### Inferences
- The land-cover and breast-cancer papers are the strongest because they make comparative claims (readout vs readout, architecture vs architecture) that noise could reorder; a single accuracy number from a weak classifier cannot do that.
- A useful common design: one batch testing whether the simulation ranking of 2-3 variants survives on two vendors.

### Gaps
- I did not find a 2025-2026 small gate-based Born-machine paper meeting all criteria; recent IQP Born-machine work either runs hardware already or is far too large.
- Author code availability was checked only by scanning HTML for repository links.

## Which papers on gradient estimators, shot allocation, error mitigation or noise-robust training are tested only in simulation and name hardware as next?

### Takeaway
Explicit deferrals exist mainly for noise studies (2604.11541, 2604.17515) and one shot-allocation study (2612.04756). The strongest estimator paper (2606.09734) never states that hardware is untested as future work.

### Cited Findings

**10. arXiv:2612.04756** — "Shots Are Not Enough: Mask Coverage and Shot Precision in Adversarial Evaluation of Stochastic Quantum Neural Networks". Pablo Rivas. Submitted 2026-12-03. [abs](https://arxiv.org/abs/2612.04756)
- Claim: larger budgets modestly strengthen attacks; fixed-budget mask/shot reallocations have small, inconsistent effects; the validation-selected SPSA is weaker than parameter shift in all 18 strata per dataset. — [full text](https://arxiv.org/html/2612.04756)
- Open statement (Sec. 5): "QPU replication would extend the study to device-level effects from transpilation, noise, drift, readout, and mitigation". Appendix section "What hardware validation would test" calls replication "a valuable external-validity extension". — [full text](https://arxiv.org/html/2612.04756)
- Size: 1-qubit (9 droppable rotations) and 2-qubit (36) classifiers; budgets 128/512/2048 split over 1, 4 or 16 masks. The full study is ~301 million simulated executions. — [full text](https://arxiv.org/html/2612.04756)
- Match: **medium**. A tiny subset is very cheap (est. 16 masks x 2 estimators x 3 inputs = about 100 circuits x 128 shots, ~$6 Cepheus) and tests SPSA vs parameter-shift on real devices. But near-zero two-qubit gates means devices add little beyond readout noise.

**11. arXiv:2604.11541** — "A Systematic Study of Noise Effects in Hybrid Quantum-Classical Machine Learning". Bose, Faryad. Submitted 2026-04-13. [abs](https://arxiv.org/abs/2604.11541)
- Claim: simulated circuit noise drops mean test accuracy from ~76% to 39.15% (training 38.67%) on Titanic with a ZZ feature map. — [full text](https://arxiv.org/html/2604.11541)
- Open statement (Sec. VI): "validating these findings on real quantum hardware remains an important direction for future work." — [full text](https://arxiv.org/html/2604.11541)
- Match: **medium**. A sharp falsifiable number, and in my judgment implausible for a small circuit on current devices (below 50% on a binary task suggests noise strengths or a pipeline artefact). About 100 inference circuits would likely contradict it. Qubit and gate counts were not stated in what I read; reproduction needs their setup.

**12. arXiv:2604.17515** — "Robustness Evaluation of Hybrid Quantum Neural Networks under Noise Models via System-Level Error Mitigation". Njiki, Innan, Marchisio, Kashif, Dricot, Shafique. Submitted 2026-04-19. [abs](https://arxiv.org/abs/2604.17515)
- Claim: ZNE, dynamical decoupling and layerwise Richardson extrapolation follow the unmitigated degradation; no method consistently restores performance (Iris, five noise channels). — [full text](https://arxiv.org/html/2604.17515)
- Open statement (Sec. V): "Future work will extend these analyses to real quantum hardware, deeper circuit topologies, and adaptive mitigation strategies" — [full text](https://arxiv.org/html/2604.17515)
- Size: 3 qubits, 4 StronglyEntanglingLayers, 36 quantum parameters. — [full text](https://arxiv.org/html/2604.17515)
- Match: **medium**. Gate-folding ZNE on 30 test points x 3 noise scales is ~90 circuits (est.), about 12 CNOT at scale 1. A null result on two vendors would be informative; DD needs compiler control that may be awkward through Braket.

**13. arXiv:2606.09734 (near miss: no explicit hardware deferral)** — "Adaptive directional gradients for parameterised quantum circuits". Coyle, Raj, Umathe, Cherrat, Kashefi. Submitted 2026-06-08. [abs](https://arxiv.org/abs/2606.09734)
- Claim: forward-gradient estimators interpolating SPSA and parameter-shift, with adaptive direction and shot allocation (QUIVER); numerics include 10-qubit VQE and QAOA up to 16 qubits. — [full text](https://arxiv.org/html/2606.09734) (read by summarising fetch)
- What it says about hardware: "The V directional derivatives per step are independent circuit jobs and run in parallel across QPUs". It does **not** say device validation is future work; the future-work sentence I matched concerns non-linear losses. — [full text](https://arxiv.org/html/2606.09734)
- Match: **medium-high** scientifically (gradient at one point, estimator variants at equal shots, compared with exact gradient, exactly this project's demonstrated experiment), **but** it fails the "explicitly left open" criterion. V=2..50 directions x 2 circuits fits one program set per device.

### Inferences
- Estimator comparisons at a fixed parameter point are the cheapest informative experiment type here, independent of which paper motivates them.
- Braket program sets may not support non-uniform per-circuit shots conveniently; adaptive-allocation claims may need post-hoc subsampling of a uniform high-shot run.

### Gaps
- No 2025-2026 QML shot-allocation or gradient-estimator paper tested on IBM fake backends that names hardware as the next step surfaced for circuits of 10 qubits or fewer.
- The arXiv API returned HTTP 429 on all attempts, so date-sorted enumeration was not possible.

## Which papers make a quantitative hardware prediction that one batch could confirm or contradict?

### Takeaway
The most testable predictions come from papers that already ran one IBM device and concede it: decision margin vs attack exposure (2610.40701) and an honest-drift floor below a detection tolerance (2605.25066). Both transfer directly to Rigetti/IQM.

### Cited Findings

**14. arXiv:2610.40701** — "FGSM Attack Transferability from Simulation to Quantum Hardware in Network Intrusion Detection". Ajmal, Halunen, Maußner, Reers, Khan. Submitted 2026-10-28. [abs](https://arxiv.org/abs/2610.40701)
- Claims: adversarial inputs built on a noiseless simulator succeed on IBM Fez at the predicted rate; low-margin models lose half their detections to very small input changes; "Contraction alone preserves the sign of the expectation value and therefore cannot change a prediction"; simulated device noise raises attack success while accuracy holds. — [full text](https://arxiv.org/html/2610.40701)
- Open statement (Threats to validity): "The results come from one dataset, one binary classification task, one small circuit, and one hardware device." — [full text](https://arxiv.org/html/2610.40701)
- Size: 4 qubits, 3 layers, 24 parameters; 12 logical two-qubit gates, 27-42 after routing on Fez; 50 samples per condition at 1,024 shots. [Code](https://github.com/xeeshanajmal/qai2026-fgsm-transfer). — [full text](https://arxiv.org/html/2610.40701) (depth figures via summarising fetch)
- Match: **high**. Est. 2 models x 50 samples x {clean, 2 attack strengths} = 300 circuits x 500 shots, about $65 Cepheus; a clean+one-strength subset on two devices is ~200 circuits. Counts for: device predictions match exact-simulation predictions per sample except near zero margin, on non-IBM hardware. Against: flips at large margin, or a systematic bias/sign flip. Scoop risk: moderate.

**15. arXiv:2605.25066** — "QML-PipeGuard: Detecting Channel-Substitution Attacks on Quantum Machine Learning Pipelines in Untrusted Clouds". Esra Yeniaras. Submitted 2026-05-24. [abs](https://arxiv.org/abs/2605.25066)
- Claims: separation delta forces a contract deviation between delta/sqrt(3) and delta; honest drift about 0.067 sits below tolerance 0.15; a few thousand shots per observable suffice to detect a substituted channel. — [full text](https://arxiv.org/html/2605.25066)
- Open statement: "The evidence is one pipeline, one backend, single batched jobs". Appendix says the longer drift study "is left to future work". — [full text](https://arxiv.org/html/2605.25066)
- Size: 2-qubit QSVM (ZZFeatureMap, 2 reps) on ibm_fez, 14 circuits x 2,280 shots; raw counts archived; [code](https://github.com/schrodinket/QML-PipeGuard-v2). — [full text](https://arxiv.org/html/2605.25066)
- Match: **high** (very cheap: 14-18 circuits x 2,280 shots, about $15-18 Cepheus, $47-60 Garnet). Counts for: honest deviation on Cepheus/Garnet stays under 0.15 and the substituted channel exceeds it. Against: honest device bias alone trips the tolerance, so the contract does not port across vendors without recalibration. Single-author, unreviewed; central threat model is niche.

**16. arXiv:2606.20183** — "Entanglement and noise as spectral knobs of quantum kernel classifiers". Xu, Zeng, Paisley, Zhao. Submitted 2026-06-18. [abs](https://arxiv.org/abs/2606.20183)
- Prediction: any isotropic noise "is exactly a rescaling" of the SVM constant C; the noisy kernel at C predicts as the noiseless kernel at (1-p)^2 C; fixed-C noise gains vanish once C is tuned. — [full text](https://arxiv.org/html/2606.20183)
- Hardware status: tested on IBM Heron (ibm_kawasaki), 130 circuits, 21 observables, 4,096 shots, 6-qubit all-to-all map at L=3. "Applying the tuned-regularizer control to trained quantum models" is named a next step; I found no explicit cross-vendor statement. [Code and IBM records](https://github.com/xujianscut/quantum-kernel-spectral-knobs). — [full text](https://arxiv.org/html/2606.20183)
- Match: **medium-low**. Ready-made 130-circuit replication (about $250 at their shots; ~$35 Cepheus at 500), but all-to-all L=3 at 6 qubits is ~90 CNOTs (my estimate) before routing.

**17. arXiv:2601.23084** — "The Cross-Kernel Margin: A Robustness Measure for Quantum Kernel Methods". Govender, Sinayskiy. Submitted 2026-01-30. [abs](https://arxiv.org/abs/2601.23084)
- Prediction: deviation of the cross-kernel inverse squared margin is bounded under local depolarizing noise; ibm_fez and FakeFez deviations were below the bound. — [full text](https://arxiv.org/html/2601.23084)
- Open statement (Sec. 8): "our study does not include the effects of shot noise or other hardware-induced noise sources, such as cross-talk." Sec. 7.2 lists these as "an important avenue for future work." — [full text](https://arxiv.org/html/2601.23084)
- Size: 2 qubits, one layer on hardware; subsets of 20-45 samples; [code](https://github.com/saarishag/cross_kernel_margin_nisq). — [full text](https://arxiv.org/html/2601.23084)
- Match: **medium-low**. Very cheap (20 samples = 190 pairs, ~$80 Cepheus at 1,000 shots), but an upper bound that is rarely violated is weakly informative.

**18. arXiv:2603.21300** — "The Average Relative Entropy and Transpilation Depth determines the noise robustness in Variational Quantum Classifiers". Shinde, Meijer-van de Griend, Nurminen. Submitted 2026-03-22. [abs](https://arxiv.org/abs/2603.21300)
- Prediction: keep log-DTSAE (log of transpiled depth over sqrt average relative entropy) under 3.5 to limit sim-to-device accuracy deviation; threshold device-dependent. 8-qubit binary classifiers. — [full text](https://arxiv.org/html/2603.21300)
- Hardware status: mostly fake backends; limited IBM runs; IQM Garnet/Emerald noise models or accessible devices (text is ambiguous about real IQM runs). "More evaluations for real quantum device evaluations are in progress." No Rigetti device is mentioned. [Code](https://github.com/AakashShindeHelsinki/NoisyDev_Testing_and_Ent_Data_Processing). — [full text](https://arxiv.org/html/2603.21300)
- Match: **medium**. A few models on either side of the threshold on Cepheus is a clean out-of-sample test. Weak point: a device-dependent threshold can absorb a miss, and the authors are still working on it.

### Inferences
- "Noisy output = rescaled ideal output, so signs survive" appears in both 2610.40701 and 2606.20183. One inference batch that logs per-sample <Z> on two vendors tests it (slope, offset, sign flips) and also scores this project's existing calibration-based noise model.
- Bias/offset from readout asymmetry is the obvious way the pure-rescaling picture fails.

### Gaps
- No paper found stating a maximum tolerable two-qubit error rate for a small QML model in a form that Cepheus/Garnet calibration values would straddle.

## Which papers tested one device (mostly IBM) and leave transfer to other architectures or vendors open?

### Takeaway
Few papers ask the cross-vendor question in those words; most concede "one device" as a limitation. The most intriguing is a catastrophic, unexplained sim-to-device failure at 3 qubits (2612.34688).

### Cited Findings

**19. arXiv:2612.34688** — "Quantum Machine-Learning Heads on DeepVariant Representations: Accuracy, Attribution and the Path to Quantum Hardware". Lazaro, Fernández-Otero, Vázquez-Pérez, Viqueira. Submitted 2026-12-21. [abs](https://arxiv.org/abs/2612.34688)
- Claim: a 3-qubit VQC misclassified 518-868 of 999 candidates on the QMIO device under three protocols, versus 2-3 errors in calibrated-noise emulation; a model trained without noise did better on device than the noise-trained one. — [full text](https://arxiv.org/html/2612.34688)
- Open statement: "The cause of the failure on the device is not analysed in this version." and "Before larger models are taken to hardware, the cause of this gap has to be identified on the device itself." — [full text](https://arxiv.org/html/2612.34688)
- Size: 3 qubits, transpiled depth 147, 30 two-qubit gates; 1,000 shots. [Code](https://github.com/Lmmp-02/late-fusion-variant-calling); sequencing data public. — [full text](https://arxiv.org/html/2612.34688)
- Match: **medium-high**. Running their circuit on 100 candidates on two other vendors (~$43 Cepheus, $145 Garnet, or 50 candidates for half) says whether the failure is circuit-intrinsic or device/toolchain-specific. Risks: trained weights and encoded features may not be in the repository (not checked); depends on their autoencoder; authors may resolve it in a revision.

**20. arXiv:2605.14672** — "AQKA: Active Quantum Kernel Acquisition Under a Shot Budget". Xu, Li, Zeng, Paisley, Zhao. Submitted 2026-05-14. [abs](https://arxiv.org/abs/2605.14672)
- Claim: per-pair shot allocation gains 8-29 accuracy points over uniform on concentrated simulated problems; live ibm_aachen runs gained +21.5 ± 6.7 (N=20) and +13.1 ± 7.0 (N=30) points. — [full text](https://arxiv.org/html/2605.14672) (summarising fetch)
- Open statement: "live runs are limited to 4-qubit circuits with N≤30." — [full text](https://arxiv.org/html/2605.14672)
- Match: **medium**. Cheap in shots (4-16 per pair) but circuit count (190-435 pairs) and adaptive rounds (extra task fees) dominate; cross-vendor replication of allocation vs uniform is a genuine estimator comparison.

**21. arXiv:2607.12828** — "Detecting Phishing in Ethereum Networks using Quantum Machine Learning". Guddanti, Ray, Kumavat, Prabhakar. Submitted 2026-07-14. [abs](https://arxiv.org/abs/2607.12828)
- Claim: on ibm_kingston QRAC-encoded QSVM held up (3 qubits) while a 2-qubit QRAC VQC fell from 0.89 to 0.61 macro F1; 300 test points, 128 shots. — [full text](https://arxiv.org/html/2607.12828)
- Open statement: none about other vendors; future work is "larger datasets, investigating advanced error mitigation strategies" — [full text](https://arxiv.org/html/2607.12828)
- Match: **low-medium**. A large drop on 2 qubits is suspicious enough to be worth a check, but it does not meet the explicit-statement bar.

Also relevant here: 2610.40701 (no. 14) and 2605.25066 (no. 15), both of which concede a single backend.

### Inferences
- A two-vendor rerun of a published single-IBM-device result is a low-risk, clearly framed contribution for this lab.

### Gaps
- No 2025-2026 paper found that explicitly asks whether a small-QML result carries over to trapped-ion or another named vendor.

## Are there papers asking for open raw-count datasets for small variational circuits?

### Takeaway
One paper calls for open multi-platform hardware datasets in general; none found asks specifically for raw counts from small variational circuits.

### Cited Findings

**arXiv:2601.14226** — "Deep Learning Approaches to Quantum Error Mitigation". Placidi, Williams, Rinaldi, Mills, Cîrstoiu, Eccles, Duncan. Submitted 2026-01-20. [abs](https://arxiv.org/abs/2601.14226)
- Statement (conclusions): "we emphasize the importance of open, large-scale datasets spanning multiple hardware platforms, circuit classes, and qubit counts." — [full text](https://arxiv.org/html/2601.14226)
- Their study uses IBM devices up to 5 qubits and tests transfer only between IBM QPUs (ibm_algiers to ibm_hanoi). — [full text](https://arxiv.org/html/2601.14226)

### Inferences
- This project's stored raw counts, compiled native circuits and calibration snapshots from two non-IBM vendors match "multiple hardware platforms", but a few hundred circuits is tiny next to their ~246,000; value is as an out-of-family test set, not training data. Fit: **medium** as a data release, not an experiment.

### Gaps
- I did not confirm whether their dataset is public.

## Rejected or set aside (do not re-cover), and sweep limits

### Takeaway
21 numbered entries above. Nos. 1-12 are simulation-only with a quoted open statement. No. 13 is simulation-only as far as read but has no explicit deferral. Nos. 14-20 already ran hardware on one device or vendor and are listed for the cross-vendor gap (no. 16-18 also for their predictions); no. 21 ran hardware and states nothing about other vendors. The sweep is broad but not exhaustive.

### Cited Findings
Entries marked † were judged from a search record or summarising fetch only and not verified against the abstract page.

Already ran hardware (so not simulation-only):
- 2607.11095 (shot noise as attack defense; 4 qubits on ibm_boston) — [abs](https://arxiv.org/abs/2607.11095). Low-priority cross-vendor candidate.
- 2602.24220 (2-qubit XOR, IBM inference; trivial task) — [abs](https://arxiv.org/abs/2602.24220)
- 2611.16365† (job-level QNN training, ibm_fez) — [link](https://arxiv.org/abs/2611.16365)
- 2609.38800† (CRVG gradients; 18-node hardware check) — [link](https://arxiv.org/abs/2609.38800)
- 2611.03891† (6-qubit reservoir on IBM Kingston; 80-9,360 CZ) — [link](https://arxiv.org/abs/2611.03891)
- 2606.26312† (VAE embeddings; IBM inference) — [link](https://arxiv.org/abs/2606.26312)
- 2602.19644† (spectral phase encoding; IBM SWAP-test microbenchmark) — [link](https://arxiv.org/abs/2602.19644)
- 2612.38735† (tensor-network classifiers, 96+ qubits) — [link](https://arxiv.org/abs/2612.38735)
- 2612.17060†, 2609.35163† (IQP Born machines on 54-156 qubit hardware) — [a](https://arxiv.org/abs/2612.17060), [b](https://arxiv.org/abs/2609.35163)
- 2606.03517† (on-hardware QNN training, IonQ) — [link](https://arxiv.org/abs/2606.03517)

No explicit hardware statement, or deferral is about something else:
- 2505.18478 (certified robustness to parameter noise; 12 qubits) — [abs](https://arxiv.org/abs/2505.18478)
- 2508.03446 (protein binding QNNs; says no hardware was used, but future work I could verify is about models, not devices; 4-16 qubits) — [abs](https://arxiv.org/abs/2508.03446)
- 2601.11937 (Higgs VQC, 56% accuracy; future work is QEM) — [abs](https://arxiv.org/abs/2601.11937)
- 2610.34635 (anomaly VQC; classical SVM and random forest score 100%) — [abs](https://arxiv.org/abs/2610.34635)
- 2608.16939 (SPSA tuning, 6 qubits, statevector only) — [abs](https://arxiv.org/abs/2608.16939)
- 2501.14412† (QNN noise robustness comparison) — [link](https://arxiv.org/abs/2501.14412)
- 2505.16676† (hybrid parameterized states) — [link](https://arxiv.org/abs/2505.16676)
- 2602.02962† (differentially private parameter shift) — [link](https://arxiv.org/abs/2602.02962)
- 2510.08142† (optimizer switching) — [link](https://arxiv.org/abs/2510.08142)
- 2612.31576† (block-local natural gradient, 6-12 qubits) — [link](https://arxiv.org/abs/2612.31576)
- 2510.25183† (forecasting energy accounting) — [link](https://arxiv.org/abs/2510.25183)

Infeasible or out of scope:
- 2506.08749† (superposed PQCs: post-selection plus repeat-until-success) — [link](https://arxiv.org/abs/2506.08749)
- 2512.10670† (pulse-level re-uploading) — [link](https://arxiv.org/abs/2512.10670)
- 2611.26762† (continuous Lindblad reservoir, not a gate circuit) — [link](https://arxiv.org/abs/2611.26762)
- 2603.14576† (IQP initialisation at 150 qubits) — [link](https://arxiv.org/abs/2603.14576)
- 2503.02934† (IQP generative models at ~1,000 qubits) — [link](https://arxiv.org/abs/2503.02934)
- 2601.13275†, 2602.21953† (12-qubit noisy GNN; 8-10 qubit QCNN using discarded qubits) — [a](https://arxiv.org/abs/2601.13275), [b](https://arxiv.org/abs/2602.21953)
- 2601.18060 (barren-plateau initialisation; no HTML version, not read) — [abs](https://arxiv.org/abs/2601.18060)
- 2601.18164 (quantum recurrent unit; no HTML version, not read) — [abs](https://arxiv.org/abs/2601.18164)

### Inferences
- Suggested order if only a few can be run: 14 (margin/noise, code, high), 15 (cheapest), 1 (readout ranking), 3 (artefacts released), 19 (most surprising, highest risk).

### Gaps
- arXiv's API was rate-limited throughout and OpenAlex semantic search mostly returned 503, so discovery relied on web search and OpenAlex keyword search. Recall is incomplete, especially for Born machines, ansatz design and initialisation.
- No citing-paper check was done, so any listed item may already have a hardware follow-up.
- Several HTML pages show version dates later than first submission; dates above are first submissions, contents are the version served on 2026-12-25.
