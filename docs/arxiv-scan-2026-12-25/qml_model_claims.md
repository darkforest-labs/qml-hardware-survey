# QML model claims testable by cheap inference on cloud superconducting QPUs (notes dated 2026-12-25)

> **About this note.** One of five literature notes behind the [arXiv scan of 2026-12-25](README.md). An AI research agent (Claude) wrote it while reading arXiv through a web tool that summarises pages and often cuts them short; "I" and "my" below are the agent's. Paper IDs, quotations and numbers were afterwards checked against the papers themselves, as listed under [How this was made and checked](README.md#how-this-was-made-and-checked). Fit ratings, proposed experiments, cost estimates and "not found" statements are the agent's judgment and were not reviewed. Budget remarks describe the first cap ($45, closed at $44.51); a separate $25 cap has applied since 2026-12-25 and no run is approved ([ROADMAP](../../ROADMAP.md), Phase 6).

Conventions used below. Every arXiv ID, title and author list was read from its arXiv abstract page on 2026-12-25. "Full text read" means the arXiv/ar5iv HTML was downloaded and keyword-searched for the relevant passages, not read end to end. Cost figures use $0.000425/shot (Cepheus), $0.00145/shot (Garnet) and $0.30 per task of up to 100 circuits, as given for this scan. Fit = how well the demonstrated capability (train on simulator, run forward passes on Cepheus/Garnet) can bear on the claim.

**Budget caution (from the project's records, not from research):** when this was written the spend cap was $45 with $44.51 already spent and nothing further approved. Every paid experiment below needs new approval. Several first checks are free on stored data.

## Robust encodings and "class predictions survive although expectation values shrink"

### Takeaway
The strongest fit is LaRose & Coyle (2020), which explicitly asks for its robustness results to be tested on NISQ hardware; follow-up theory (Park et al., Lee et al.) says the decision survives contraction when the sign or margin conditions hold. Some 2026 hardware data exists on margins and readout, so a new contribution has to test the *per-input prediction of which points flip*, not just "accuracy holds".

### Cited Findings

**P1. arXiv:2003.01695 | "Robust data encodings for quantum classifiers" | Ryan LaRose, Brian Coyle | 2020 | FIT: HIGH** (full text read)
- Open item, verbatim (Sec. V): "From an applications perspective, a clear task for future work is to test the ideas introduced here on a NISQ computer. While the channels we considered are standard theoretical tools for analyzing noise, more complicated effects such as crosstalk occur in real devices. Implementations on NISQ computers would assess our results in situ and potentially give additional insight into how robust encodings can be designed." — [arXiv](https://arxiv.org/abs/2003.01695)
- The same section lists "data re-uploading" robustness as further work. — [arXiv](https://arxiv.org/abs/2003.01695)
- Theorems: Theorem 1 gives conditions for complete robustness to Pauli channels; Theorem 2, complete robustness to dephasing; Theorem 3, depolarizing; Theorem 4, amplitude damping holds only for encodings satisfying a state-dependent inequality; Theorem 5, global depolarizing with a multi-qubit decision rule leaves every point robust. — [full text](https://arxiv.org/pdf/2003.01695)
- Abstract: encodings determine "the set of points which retain the same classification in the presence of noise", plus a bound on the number of robust points from fidelities between noisy and noiseless states. — [arXiv](https://arxiv.org/abs/2003.01695)
- Later work: 477 citations in OpenAlex; a citing-work filter for encoding + robustness + hardware + experiment returned 3 papers, none a direct test of the robust-point predictions. [OpenAlex citing list](https://api.openalex.org/?oql=get%20works%20with%20(experiment%20AND%20robustness%20AND%20(device%20OR%20hardware%20OR%20processor)%20AND%20(encoding%20OR%20encodings))%20in%20the%20title%20or%20abstract%20citing%20(W3009313620)%2C%20most%20cited%20first). Nearest: West et al., approximate encoding with IBM hardware runs, about depth and adversarial robustness rather than these theorems ([arXiv:2309.09424](https://arxiv.org/abs/2309.09424)).

**P2. arXiv:2104.08148 | "Robust quantum classifier with minimal overhead" | Daniel K. Park, Carsten Blank, Francesco Petruccione | 2021 | FIT: MEDIUM** (full text read)
- Claim (Sec. IV-B): under depolarizing noise on the ancilla the expectation "are reduced by a factor of 1−p, but importantly, it will not change the sign", so "classification only uses the sign of the measurement outcome"; extended to Pauli channels. Evidence shown is noisy simulation with the ibmq_rome noise model. — [arXiv](https://arxiv.org/abs/2104.08148)
- Mismatch: their classifier is a Hadamard-test/swap-test kernel classifier, not a variational classifier. — [arXiv](https://arxiv.org/abs/2104.08148)

**P3. arXiv:2211.06492 | "Some aspects of noise in binary classification with quantum circuits" | Yonghoon Lee, Doga Murat Kurkcuoglu, Gabriel Nathan Perdue | 2022 | FIT: MEDIUM-HIGH** (full text read)
- Theorem 2: under their single-qubit noise model, "as long as p<1/4 and |m(x)|>δ, the sign of m(x) remains the same" (m = margin). The abstract says a qubit's measurement is affected only by noise on that qubit, even with entanglement, under their assumptions. — [arXiv](https://arxiv.org/abs/2211.06492)
- Open (Sec. 4): their conclusion asks what happens when entangling gates or cross-talk are in the noise model ("two qubit gate performance dominates concerns") and beyond binary classification: "We aim to explore these questions in future work." — [arXiv](https://arxiv.org/abs/2211.06492)

**P4. arXiv:2009.10064 | "Optimal Provable Robustness of Quantum Classification via Quantum Hypothesis Testing" | Maurice Weber, Nana Liu, Bo Li, Ce Zhang, Zhikuan Zhao | 2020 | FIT: MEDIUM** (full text read)
- Theorem 1 certifies that the predicted class is unchanged for any state close enough to the benign one, given top and runner-up class probabilities; the abstract says it applies to natural noise as well as attacks. Stated open questions are about tightness for p_A+p_B<1 and mixed states, not hardware. — [arXiv](https://arxiv.org/abs/2009.10064)
- Partly exercised on hardware: a single-qubit re-uploading classifier on a trapped ion reports robustness with "a similar trend to those found in Weber et al." and deviations from bit- and phase-flip noise ([arXiv:2503.02436](https://arxiv.org/abs/2503.02436), Jin, Dutta, Ngo, Chattopadhyay, Mukherjee, 2025).

**Already-on-hardware context**
- XOR, 2-qubit VQC, inference-only on IBM: accuracy preserved while the decision function deviates in a structured way ([arXiv:2602.24220](https://arxiv.org/abs/2602.24220)).
- 2026 journal study (not an arXiv listing I verified): 4-qubit VQC on two IBM Heron r2 devices; readout choice changes hardware recovery from 53.0% to 94.4%, and finite-shot disagreement follows the inverse of the class-mean margin ordering, "but the hardware differences do not exhibit the same monotonic behaviour" ([Yi, EPJ Quantum Technology](https://doi.org/10.1140/epjqt/s40507-026-00570-3), abstract only).

### Inferences
- **Smallest experiment (P1, P3):** take 2–3 encodings (RY angle; a "dense" RY+RZ angle encoding; amplitude or re-uploading), same 4-qubit ansatz, trained on the simulator; for each compute from the theory/noisy DM simulation which test inputs should flip; run about 30 inputs chosen to straddle small and large margins x 3 encodings = 90 circuits, 500 shots: about $19 on Cepheus, $65.55 on Garnet. **For:** the flipped set on hardware matches the predicted set (and encodings rank as predicted). **Against:** flips on inputs the theory calls robust beyond shot-noise expectation, or ranking reversed. Choose a task with many near-boundary points, otherwise there will be ~0 flips and the test is vacuous (the existing parity run had 1 flip in 104).
- To isolate encoding from shot noise, state in advance the flip probability per input from binomial statistics at the chosen shots.
- **Free check on this project's hybrid model (my analysis, not from a paper):** with a classical linear head w·z+b, uniform contraction z→γz preserves the class only if sign(γ w·z+b)=sign(w·z+b). So a zero-bias head is immune to pure contraction and a biased one is not. This can be checked on the stored 52-input data, and "bias → 0 improves hardware agreement" could be a designed follow-up.
- Real hardware is not any one of the theorem channels, so a mismatch would show the channel model is inadequate for that device, not that a theorem is false.

### Gaps
- I did not find a later paper that tests LaRose–Coyle's robust-point sets on superconducting hardware; absence in my searches is not proof.
- A search summary claimed LaRose–Coyle's abstract mentions ibmqx4 experiments; the abstract page I fetched does not, so I discarded it.

## Sim-to-hardware transfer: normalization, noise-aware training

### Takeaway
QuantumNAT makes a precise, checkable theorem-level claim (noisy expectation = input-independent γ × ideal + β) and was shown on IBM devices; a 2026 preprint reports noise-model training failing badly on a non-IBM/non-Braket device (QMIO) and leaves the cause unanalysed.

### Cited Findings

**P5. arXiv:2110.11331 | "QuantumNAT: Quantum Noise-Aware Training with Noise Injection, Quantization and Normalization" | Hanrui Wang, Jiaqi Gu, Yongshan Ding, Zirui Li, Frederic T. Chong, et al. | 2021 (DAC 2022) | FIT: HIGH** (full text read)
- Theorem 3.1: "measurement outcome ... is transformed by the quantum noise ... with a linear map f(y_x)=γ y_x+β_x, where the translation β_x depends on the input x and quantum noises, while scaling factor γ is input independent." Post-measurement normalization across a batch is proposed on this basis. — [arXiv](https://arxiv.org/abs/2110.11331)
- Validation: "We use IBMQ quantum computers"; 6 devices, 5–15 qubits, 8192 shots. — [arXiv](https://arxiv.org/abs/2110.11331)
- The appendix proof writes a single-qubit expectation as tr(Ω ρ)-type form and sets γ from the Z component of Ω, with β depending on ρ's X and Y components. — [arXiv](https://arxiv.org/abs/2110.11331)
- I found no statement naming other platforms as future work. — [arXiv](https://arxiv.org/abs/2110.11331)

**P6. arXiv:2612.34688 | "Quantum Machine-Learning Heads on DeepVariant Representations: Accuracy, Attribution and the Path to Quantum Hardware" | Javier Lazaro, Nicolás Fernández-Otero, Jorge Vázquez-Pérez, José Daniel Viqueira | 2026-12-21 | FIT: HIGH for the question, MEDIUM for reproducing their model** (full text read)
- Finding: a 3-qubit VQC misclassifies 518–868 of 999 candidates on the QMIO computer versus 2–3 with the calibration-based noise model; "a model trained without noise makes fewer errors on the device than the model trained with the noise model." — [arXiv](https://arxiv.org/abs/2612.34688)
- Open (Limitations): "The cause of the failure on the device is not analysed in this version... two readings open: the device output no longer carries the class of the candidate, or it carries it in a form that the noise model does not reproduce". Conclusion: "Before larger models are taken to hardware, the cause of this gap has to be identified". — [arXiv](https://arxiv.org/abs/2612.34688)
- Too new (four days old) for any citing work. — [arXiv](https://arxiv.org/abs/2612.34688)

**Other**
- XOR VQC: "systematically studying the gap between simulation and real hardware as circuit depth and qubit count grow remains essential" ([arXiv:2602.24220](https://arxiv.org/abs/2602.24220), Miras Seilkhan, Adilbek Taizhanov, 2026, Sec. 6.6). FIT LOW-MEDIUM: the paper is small and the question generic.
- Triplet-loss encoding trained in simulation, run through Braket: 96.8% on IQM Garnet (equal to simulation) versus 50% on Rigetti Ankaa-3 ([arXiv:2509.15705](https://arxiv.org/abs/2509.15705), Mordacci, Pandey, Santini, Amoretti, 2025). It leaves no hardware question open; it is a precedent for device-dependent transfer.

### Inferences
- **P5, free first test:** regress hardware ⟨Z_q⟩ on ideal ⟨Z_q⟩ per qubit over the 52 stored inputs on each device. A single γ per qubit with small input-dependent residual (beyond binomial error ≈ 1/√200 ≈ 0.07) supports the theorem; structured residuals or input-dependent slope count against it. Then compare raw, batch-normalised and γ-rescaled accuracy, also free.
- My judgment: the derivation covers one fixed channel acting on the state before measurement; it need not hold when noise is interleaved with data-dependent gates, so a deviation is plausible and would be a real (if modest) finding.
- **P5 paid follow-up:** a task with many small-margin inputs, 3 training variants (plain, noise-injected, normalised) x 30 inputs = 90 circuits x 500–1,000 shots: about $19–39 (Cepheus). For: noise-injected/normalised beats plain by more than shot noise. Against: no difference or reversal.
- **P6:** an analogue (not replication) is train-noiseless vs train-with-calibration-noise-model, 3-qubit, 2 models x 50 inputs = 100 circuits x 1,000 shots ≈ $42.80 Cepheus per device run. For their pattern: noise-trained does worse on hardware than noiseless-trained. Against: noise-trained equal or better. Cannot diagnose QMIO itself (not on Braket).

### Gaps
- "RoQNN" (earlier name some cite for this work) was not separately verified; I list only QuantumNAT.
- I did not check QuantumNAT's citing papers for a test on Rigetti/IQM of the linear-map theorem.

## Benchmarking against classical models; is the quantum layer doing anything?

### Takeaway
Bowles et al. pose "do quantum components in hybrid models help?" about an architecture very like this project's, but from noiseless simulation; most of this question is answerable free by simulation, and hardware adds only the "does any simulated benefit survive inference noise" piece.

### Cited Findings

**P7. arXiv:2403.07059 | "Better than classical? The subtle art of benchmarking quantum machine learning models" | Joseph Bowles, Shahnawaz Ahmed, Maria Schuld | 2024 | FIT: MEDIUM** (full text read)
- Sec. VI.1: "The central question for such a hybrid model is whether or not the 'quantum layer' plays a qualitatively different role to a possible classical layer." The best QNN, DressedQuantumCircuitClassifier (a neural net with one layer replaced by a variational circuit), "followed the classical neural network closely". — [arXiv](https://arxiv.org/abs/2403.07059)
- Abstract: classical models outperform out of the box; removing entanglement often results "in as good or better performance". — [arXiv](https://arxiv.org/abs/2403.07059)
- Benchmarks include a "Hyperplanes and parity" generator. — [arXiv](https://arxiv.org/abs/2403.07059)
- The text frames simulation as the tool used "before noise-free hardware is available"; my keyword search found no explicit call for noisy-hardware data. — [arXiv](https://arxiv.org/abs/2403.07059)

**P8. arXiv:2601.04732 | "The Role of Quantum in Hybrid Quantum-Classical Neural Networks: An Empirical Assessment" | Dominik Freinberger, Philipp Moser | 2026 | FIT: MEDIUM** (full text read)
- "a significant open question remains regarding the specific contribution of quantum components"; in most cases performance deteriorates when quantum components replace matched classical layers. — [arXiv](https://arxiv.org/abs/2601.04732)
- Limitations: "experiments used ideal, noise-free simulations, a simplification favoring quantum components, whereas real hardware noise ... may introduce additional challenges". Entanglement's role is left as "an important open question". — [arXiv](https://arxiv.org/abs/2601.04732)

**Parity**
- The classic parity separation is about learning parity with noisy quantum oracle examples, already shown on five superconducting qubits; it is not about a variational classifier on classical bit strings ([arXiv:1407.5088](https://arxiv.org/abs/1407.5088), seen only through search results, not verified, not counted).

### Inferences
- **P7/P8 experiment:** full hybrid vs no-entanglement ablation, trained on the simulator on parity, 2 models x 16–52 inputs, 500 shots ≤ 104 circuits (2 tasks): ≈ $22.70 Cepheus. For "the quantum layer matters": the entangled model beats the ablation on hardware as it does ideally. Against: ablation matches it. The classical-layer replacement and surrogate arms are free.
- This project's 1.000 vs 0.962 (long-training classical) on 4-bit parity is not evidence of a quantum benefit: it is a very small task and parameter budget, and a 4-qubit model simulates exactly, so nothing here speaks to advantage.

### Gaps
- I did not find a 2024–2026 paper stating a testable small-scale claim that variational quantum classifiers beat classical networks on parity.
- I did not retrieve published rebuttals to Bowles et al.

## Classical surrogates, shadows, random Fourier features

### Takeaway
The open hardware-facing question is what a surrogate built from noisy outputs reproduces; one IBM proof of concept (Hernicht et al. 2025) exists, and a September 2026 paper explicitly names hardware-executed QNN comparisons as future work.

### Cited Findings

**P9. arXiv:2206.11740 | "Classical surrogates for quantum learning models" | Franz J. Schreiber, Jens Eisert, Johannes Jakob Meyer | 2022 | FIT: MEDIUM** (full text read)
- Claim: large classes of re-uploading models have a classical surrogate that reproduces input-output relations; in numerics the quantum model shows no advantage. No hardware open question found. — [arXiv](https://arxiv.org/abs/2206.11740)

**P10. arXiv:2508.06131 | "Enhancing the Scalability of Classical Surrogates for Real-World Quantum Machine Learning Applications" | Philip Anton Hernicht, Alona Sakhnenko, Corey O'Meara, Giorgio Cortiana, Jeanette Miriam Lorenz | 2025 | FIT: MEDIUM** (full text read)
- "the output of a noisy quantum circuit cannot be easily represented by a Fourier series"; hardware study on ibm_kyiv, 4-qubit, small case (surrogate MSE 0.013; with error mitigation 0.0164 vs quantum model 0.0177); noisy-sim demand grows sharply; authors call for further investigation into error mitigation. — [arXiv](https://arxiv.org/abs/2508.06131)
- So the question "can a surrogate be built from hardware outputs" is partly answered (IBM, regression). — [arXiv](https://arxiv.org/abs/2508.06131)

**P11. arXiv:2610.00841 | "Neural Fourier Surrogates for Data Reuploading Quantum Neural Networks" | Oliver Knitter, Jonathan Mei, Sang Hyub Kim, Chi Chen, Masako Yamada, et al. | 2026 | FIT: MEDIUM-HIGH** (full text read)
- Future work: "comparisons between NFS and QNNs that have been executed on quantum hardware (Knitter et al., 2026)". — [arXiv](https://arxiv.org/abs/2610.00841)

**P12. arXiv:2210.13200 | "Classically Approximating Variational Quantum Machine Learning with Random Fourier Features" | Jonas Landman, Slimane Thabet, Constantin Dalyac, Hela Mhiri, Elham Kashefi | 2022 | FIT: LOW** (full text read)
- "the main ones [limits] remain to be measured on real and larger scale quantum computers. We leave this research for future work." The emphasis is on larger scale. — [arXiv](https://arxiv.org/abs/2210.13200)

**Related:** "Shadows of quantum machine learning" (Jerbi, Gyurik, Marshall, Molteni, Dunjko, 2023, [arXiv:2306.00061](https://arxiv.org/abs/2306.00061)) says it resolves its two key theoretical questions and states a learning separation under complexity assumptions; a 4-qubit experiment cannot test that. FIT LOW, not counted.

### Inferences
- **Surrogate experiment (P9–P11):** for a small re-uploading or angle-encoded model the Fourier spectrum is finite (one RY per feature, 4 features: at most 3^4=81 frequency vectors). Sample the trained circuit on hardware on a grid of 81–100 points (1 task) x 1,000 shots, fit a surrogate, then score it against (a) noiseless model and (b) 20–50 held-out hardware points. ≈ $42.80 Cepheus for 100 circuits; ≈ $25 at 500–600 shots. For "noisy model is still Fourier-representable with the same spectrum": surrogate predicts held-out hardware values within shot noise. Against: structured residual. My judgment: with fixed gate noise and fixed angle-gate implementation the noisy expectation stays a trigonometric polynomial of the same degree in each encoded angle, so a clean failure would point to angle-dependent compilation/pulses or drift; verify the compiled circuits keep one native rotation per angle.
- For the hybrid model, the surrogate must be in the post-linear-layer angles, not raw inputs.

### Gaps
- I did not fetch the "Knitter et al., 2026" hardware paper cited by P11 to see whether it already covers this.

## Quantum kernels at small scale

### Takeaway
Concentration theory is about scaling with qubit number and cannot be tested meaningfully by ≤100 entries at 4–8 qubits; the small-scale noise-as-regularisation claims are the testable part, and two already have hardware data.

### Cited Findings

**P13. arXiv:2208.11060 | "Exponential concentration in quantum kernel methods" | Supanut Thanasilp, Samson Wang, M. Cerezo, Zoë Holmes | 2022 | FIT: LOW-MEDIUM** (full text read)
- Claim: kernel values can concentrate exponentially in qubit number from expressivity, entanglement, global measurement or noise, leaving predictions insensitive to inputs at polynomial shots; verified numerically. — [arXiv](https://arxiv.org/abs/2208.11060)

**P14. arXiv:2606.20183 | "Entanglement and noise as spectral knobs of quantum kernel classifiers" | Jian Xu, Delu Zeng, John Paisley, Qibin Zhao | 2026 | FIT: MEDIUM** (full text read)
- Claim: isotropic noise is exactly a rescaling of the SVM C, so "reported noise benefits are mostly implicit regularization"; checked on ibm_kawasaki (130 circuits, 6 qubits): slope 0.72, accuracy 0.863→0.900 at C=10, gain vanishes with C tuned. — [arXiv](https://arxiv.org/abs/2606.20183)
- Next step stated (Sec. VI): "applying the tuned-regularizer control to trained quantum models" and predicting when anisotropic noise helps. — [arXiv](https://arxiv.org/abs/2606.20183)

**P15. arXiv:2204.12192 | "Noisy Quantum Kernel Machines" | Valentin Heyraud, Zejian Li, Zakari Denis, Alexandre Le Boité, Cristiano Ciuti | 2022 | FIT: LOW** (full text read)
- Claim: decoherence acts as implicit regularization (bound via average purity); exact simulations of driven-dissipative spin chains, not gate circuits. — [arXiv](https://arxiv.org/abs/2204.12192)

**P16. arXiv:2103.16774 | "Towards understanding the power of quantum kernels in the NISQ era" | Xinbiao Wang, Yuxuan Du, Yong Luo, Dacheng Tao | 2021 | FIT: LOW** (full text read)
- Claim: kernel advantage vanishes for large data, few shots, large noise; already includes IBMQ-Melbourne data. — [arXiv](https://arxiv.org/abs/2103.16774)

**Answered:** Hubregtsen et al., [arXiv:2105.02276](https://arxiv.org/abs/2105.02276), studied depolarising-noise mitigation of embedding kernels and ran a 3-qubit kernel on IonQ via Amazon Braket.

### Inferences
- **P14 experiment:** best done with projected features (one circuit per sample, 1–3 measurement bases) rather than pairwise entries: 50 train + 40 test = 90 circuits x 500 shots ≈ $19.40 Cepheus. For: hardware gain at fixed C disappears once C is tuned. Against: a gain (or loss) that survives C tuning, pointing to anisotropic noise. It is a replication on a second platform, not a new claim.
- A 100-entry pairwise budget gives only a ~14x14 Gram matrix, too small for accuracy claims.

### Gaps
- No paper found with an untested small-scale numeric prediction about concentration that fits ≤100 circuits.

## Adversarial robustness, generalization bounds, re-uploading

### Takeaway
These are weaker fits: the Du et al. noise-protection effect has been looked at on a trapped ion, and generalization bounds are too loose at this size to be falsified.

### Cited Findings

**P17. arXiv:2003.09416 | "Quantum noise protects quantum classifiers against adversaries" | Yuxuan Du, Min-Hsiu Hsieh, Tongliang Liu, Dacheng Tao, Nana Liu | 2020 | FIT: LOW-MEDIUM** (full text read)
- Claim: depolarisation noise gives a robustness bound against adversaries that improves with noise; "It remains exciting work for future investigation to see in the general multiqubit case if other natural sources of quantum noise can be harnessed for adversarial protection." — [arXiv](https://arxiv.org/abs/2003.09416)
- Partial hardware follow-up: trapped-ion single-qubit study says depolarization advantages "can be leveraged in real NISQ devices, provided that other sources of noise ... are properly mitigated" ([arXiv:2503.02436](https://arxiv.org/abs/2503.02436)).

**P18. arXiv:2410.19921 | "Method for noise-induced regularization in quantum neural networks" | Viacheslav Kuzmin, Wilfrid Somogyi, Ekaterina Pankovets, Alexey Melnikov | 2024 | FIT: LOW-MEDIUM** (full text read)
- Claim: tuning noise level improves validation loss on regression; evidence is noisy simulation including an ibm_kingston model; hardware transition noted as a challenge, and they note Rigetti/IonQ noise figures relative to the optimum. — [arXiv](https://arxiv.org/abs/2410.19921)

**P19. arXiv:2111.05292 | "Generalization in quantum machine learning from few training data" | Matthias C. Caro, Hsin-Yuan Huang, M. Cerezo, Kunal Sharma, Andrew Sornborger, et al. | 2021 | FIT: LOW** (full text read)
- Bound ~√(T/N); stated open questions concern exponential-size models and distribution-specific tightenings, not hardware. — [arXiv](https://arxiv.org/abs/2111.05292)

**Re-uploading:** Pérez-Salinas, Cervera-Lierta, Gil-Fuster, Latorre, [arXiv:1907.02085](https://arxiv.org/abs/1907.02085): simulation benchmarks; single-qubit hardware implementations have followed (trapped ion, [arXiv:2503.02436](https://arxiv.org/abs/2503.02436)). No open hardware claim located; not counted.

### Inferences
- P17/P18 need a controllable noise strength; on Braket without pulse access this means random-Pauli insertion or gate folding (extra circuits). An adversarial test would be: craft perturbations in simulation, run clean and perturbed inputs (30 + 30 = 60 circuits x 500 shots ≈ $13 Cepheus) and see whether hardware flips fewer of them than the exact model. Contraction alone does not move an argmax, so I expect little effect; an outcome either way is weak evidence about a bound.

### Gaps
- I did not verify a multiqubit superconducting test of the Du et al. bound either way.

## Recent (2024–2026) simulation-only model proposals, and ranked shortlist

### Takeaway
Few recent simulation-only papers make a sharp enough claim; the best-value program is: (1) free re-analysis of stored data for P5 and the bias/contraction condition, (2) a multi-encoding margin-flip experiment for P1/P3, (3) a hardware-built Fourier surrogate for P9–P11.

### Cited Findings
- Pulse-based re-uploading (Acedo, Rodriguez-Grasa, Garcia-Azorin, Gonzalez-Conde, [arXiv:2512.10670](https://arxiv.org/abs/2512.10670)) claims noise resilience in simulation; it needs pulse control, outside the demonstrated gate-model setup. Not counted.
- Unambiguous (Hamming-distance) classifier (Ptáček, Lewandowska, Kukulski, [arXiv:2511.09204](https://arxiv.org/abs/2511.09204)) reports in simulation a 6.9-point gain falling to about 3.1 points under noise with 8x fewer circuit executions. It is a post-processing rule, so cheap to test on hardware; I did not locate an explicit hardware-future-work sentence. Possible extra, FIT MEDIUM, not counted.
- Noise-induced equalization (Scala, Guarnieri, Lucchi, [arXiv:2511.09428](https://arxiv.org/abs/2511.09428)) is simulation-only and concerns training; outside inference scope. Not counted.
- **Do not use:** [arXiv:2602.14735](https://arxiv.org/abs/2602.14735) ("Signal Horizon", noisy-encoding accuracy prediction) is withdrawn; its author comment says it "should not be cited for these claims."

Ranked list of the 19 counted papers:

| Fit | Papers |
|---|---|
| High | P1 LaRose–Coyle; P5 QuantumNAT; P6 DeepVariant heads |
| Medium-high | P3 Lee et al.; P11 Neural Fourier Surrogates |
| Medium | P2 Park et al.; P4 Weber et al.; P7 Bowles et al.; P8 Freinberger–Moser; P9 Schreiber et al.; P10 Hernicht et al.; P14 Xu et al. |
| Low-medium / low | P12 Landman; P13 Thanasilp; P15 Heyraud; P16 Wang; P17 Du; P18 Kuzmin; P19 Caro |

### Inferences
- Everything here is replication or small-scale validation, not evidence about quantum advantage. The defensible contributions are: second-vendor (Rigetti/IQM) evidence for claims shown on IBM or in simulation, with raw counts and calibration snapshots, and pre-registered per-input flip predictions.
- One run per device is one calibration day; claims about ranking should be repeated or worded as single-calibration observations.

### Gaps
- OpenAlex search quota and arXiv API rate limits restricted systematic forward-citation checks; "not yet answered on hardware" is established only for what the searches surfaced, and citing papers were checked mainly for P1.
- Keyword search of full texts can miss open statements phrased differently.
