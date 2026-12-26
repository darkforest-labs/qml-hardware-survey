# Cloud quantum computing: queueing, cost, reproducibility and benchmarking questions that a small Braket run could bear on

> **About this note.** One of five literature notes behind the [arXiv scan of 2026-12-25](README.md). An AI research agent (Claude) wrote it while reading arXiv through a web tool that summarises pages and often cuts them short; "I" and "my" below are the agent's. Paper IDs, quotations and numbers were afterwards checked against the papers themselves, as listed under [How this was made and checked](README.md#how-this-was-made-and-checked). Fit ratings, proposed experiments, cost estimates and "not found" statements are the agent's judgment and were not reviewed. Budget remarks describe the first cap ($45, closed at $44.51); a separate $25 cap has applied since 2026-12-25 and no run is approved ([ROADMAP](../../ROADMAP.md), Phase 6).

Research date: 2026-12-25. 29 main entries (some are context or weak fits, rated as such), tagged Q (queue/cloud), C (cost), R (reproducibility), B (benchmarking), P (placement/calibration).

**How to read this.** For each key question, "Cited Findings" holds only what the papers or sources say, and "Inferences" holds the fit rating, proposed experiment, pass/fail criterion and follow-up status (my judgment), under the same tag.

**Verification.** IDs, titles and authors were confirmed on arXiv pages (abs, HTML or PDF) unless an entry says otherwise. Full-text reading went through a web tool that summarises and often truncated long papers; the quotations were checked against the papers afterwards (see the note above). Where only the abstract was read, the entry says so.

**Cost arithmetic.** Cepheus: $0.30 per task + $0.000425 per shot. Garnet: $0.30 + $0.00145 per shot. "One task" assumes a program set of at most 100 circuits. Before relying on any estimate, check that the shot allocation the protocol needs is allowed inside a program set.

**Ranking (my judgment), strongest first:** B1 GHZ repeat-over-days; C1 Quantum FinOps; R4 calibration simulator across sessions; C2/C3 measured bill against published training-cost estimates (no new runs); Q1 and Q3 queue/calibration-crossover data (stored records, anecdotal); R3 ZNE drift; P1 noise-aware placement; R5 ZZ-kernel cross-device; B3 Bell/GHZ/QFT re-run.

---

## Key question 1: Cloud workload and queue studies (IBM-only, missing Braket data, opaque waits)

### Takeaway
The classic queue studies are IBM-only and ask for queue-time prediction research. Ten paid calls cannot be a workload study, and a public minute-resolution Braket/IBM/IonQ queue dataset (Oct to Dec 2026) already exists, so the distinctive contribution is per-task evidence that reported queue position did not track the actual wait.

### Cited Findings

#### Q1. arXiv:2203.13121 - "Quantum Computing in the Cloud: Analyzing job and machine characteristics" - Gokul Subramanian Ravi, Kaitlin N. Smith, Pranav Gokhale, Frederic T. Chong (IISWC 2021; arXiv 2022). Read: PDF pages 1-10.
- Scope: "We focus on IBM Quantum systems", over 6,000 jobs on 20+ machines. — [arXiv PDF](https://arxiv.org/pdf/2203.13121)
- Sec. V-E: "Queuing time will grow more challenging to predict... Research on predicting queuing times with quantitative confidence levels, as pursued in HPC [18], are worth pursuing." — [arXiv PDF](https://arxiv.org/pdf/2203.13121)
- Sec. V-D: they estimate "over 20% of our studied quantum jobs were compiled with device information from an older calibration cycle but were executed on the machine after a new calibration", noting these are "only coarse estimates based on queuing and execution time stamps". — [arXiv PDF](https://arxiv.org/pdf/2203.13121)
- Median queue about 60 minutes; about 10% of jobs waited a day or longer (Sec. III-B). — [arXiv PDF](https://arxiv.org/pdf/2203.13121)

#### Q2. arXiv:2203.13260 - "Adaptive job and resource management for the growing quantum cloud" - Gokul Subramanian Ravi, Kaitlin N. Smith, Prakash Murali, Frederic T. Chong (QCE 2021). Abstract only.
- Predicts per-machine queuing time from execution-time estimates; evaluated on simulated IBM machines, reporting over 3x lower wait. — [arXiv abs](https://arxiv.org/abs/2203.13260)

#### Q3. arXiv:2607.09151 - "Hybrid Quantum and Classical Workload Management with Graph-based Scheduling" - Vanessa Sochat, Daniel Milroy (2026). Read: HTML (authors taken from search listing plus HTML).
- Used Braket SV1, DM1, TN1, Rigetti Cepheus, IQM Emerald and Garnet; no IBM hardware. — [arXiv HTML](https://arxiv.org/html/2607.09151)
- Reports one "2.66 hour device queue on iqm_emerald"; calls queue depths "largely unpredictable"; says queue depth is the only vendor-provided information and is not a full estimate of time to start; did not measure how often long waits occur and says more work is needed on vendor queue availability and depth patterns (paraphrase). — [arXiv HTML](https://arxiv.org/html/2607.09151)
- A related dataset, "Quantum vendor queue observations: minute-resolution queue depth, pending jobs, and advertised wait across Braket, IBM, and IonQ" (V. Sochat, Zenodo v2, 2026-12-20; daily files 2026-10-25 to 2026-12-19; no linked paper). Rigetti coverage is suggested by a keyword but I did not open the files. [Later check, 2026-12-25: the record's Braket file was downloaded for the re-analysis. It covers 2026-10-14 to 2026-12-19 and includes Rigetti Cepheus. The record's version field is empty, so the label "v2" and the start date given here are unconfirmed. See `analysis/README.md`.] — [Zenodo](https://zenodo.org/records/24756547)

#### Q4. arXiv:2601.09943 - "Three Months in the Life of Cloud Quantum Computing" - Darrell Teegarden, Allison Casey, F. Gino Serpa, Patrick Becker, Asmita Brahme, Saanvi Kataria, Paul Lopata (2026). Read: HTML.
- Over 5,000 QFT jobs on Braket and Azure, mid-Sept to mid-Dec 2024; devices included IonQ, IQM Garnet, Quantinuum; Rigetti Ankaa-2 had been retired and was omitted. — [arXiv HTML](https://arxiv.org/html/2601.09943)
- AWS gave only limited queue information; Future work (Sec. V) includes "Support for additional services and machines in the provider/machine matrix". — [arXiv HTML](https://arxiv.org/html/2601.09943)

#### Q5. arXiv:2411.15631 - "Understanding and Estimating the Execution Time of Quantum Circuits" - Ning Ma, Heng Li (v2 2025). Read: HTML, first ~100k characters.
- "all the real devices and corresponding simulators used in this study are based on the superconducting qubit technology" (Sec. 4.2); approach "targets current backends" of Qiskit/IBM Quantum (Sec. 2.1); wider generality across platforms is a stated goal not demonstrated (Sec. 3.3). — [arXiv HTML](https://arxiv.org/html/2411.15631v2)

#### Q6. arXiv:2604.05505 - "Qurator: Scheduling Hybrid Quantum-Classical Workflows Across Heterogeneous Cloud Providers" - Sinan Pehlivanoglu, Ulrik de Muelenaere, Peter Kogge, Amr Sabry (2026). Read: HTML.
- Estimates waits with a time-of-day Gaussian kernel over historic observations; simulator driven by four months of queue data from 11 devices; says submitting tens of thousands of real jobs is impractical; Braket is not among the evaluated providers. — [arXiv HTML](https://arxiv.org/html/2604.05505v1)

### Inferences

**Q1 - fit: medium.** Why: non-IBM provider, per-task created/running/ended times and a pre-submission snapshot, which is the input a confidence-bounded predictor needs. The 5.5 h case with position stuck at 91 for five hours is a concrete counter-example to "queue position predicts wait". Smallest test: stored records only; tabulate reported queue depth against actual wait for all 138 tasks, and count tasks whose calibration snapshot time differs between submission and execution (only possible if calibration timestamps were stored for both; check). For/against: a weak or non-monotonic depth-to-wait relation supports "unpredictable and opaque"; a tight relation would count against. Limits: 138 tasks in 10 calls are strongly clustered (about 10 independent waiting episodes), so no distribution or rate can be claimed. Later work: Q3, Q4, Q6 and the Zenodo dataset partly cover non-IBM queues; OpenAlex shows 127 citations for Q1, and I did not screen them all.

**Q2 - fit: low.** The premise that queue time follows from execution-time estimates of queued jobs cannot be tested without queue internals. One stall where seconds-long work waited hours is an anecdote against it for Braket. Stored records only. For/against: waits unrelated to task size. Later: Q6 and others replace it with history-based estimates. Note the newest 30 of 61 post-2023 citing works showed no Braket queue measurement by title.

**Q3 - fit: medium.** Closest match: same provider and two of the same devices, and it explicitly lacks frequency data. Smallest contribution: publish per-task wait, reported depth and execution-window status; compare the stall date with the Zenodo observations if it falls inside 2026-10-25 to 2026-12-19. That cross-check is free and is the most useful thing available here: an independent submitted-task record against polled advertised depth. For/against: polled data showing normal depth during a multi-hour stall supports "advertised depth is not sufficient". Later: the dataset itself (no paper yet).

**Q4 - fit: medium-low.** Adds a later period, Cepheus, and billed-versus-predicted cost. No statement that data is wanted beyond the machine-matrix future-work line. Six citing works; none repeats the queue measurement (C1 is one of them).

**Q5 - fit: medium-low.** Braket running-to-ended times versus shot count and circuit count give a non-IBM execution-time data point from stored records. Program-set timing is per task, not per circuit, so only task-level models can be tested. For: an IBM-style model fails to transfer or needs different coefficients. Later coverage: I did not check citing papers.

**Q6 - fit: low.** Records are too few to validate a time-of-day kernel; the Zenodo dataset is far better for that. Later coverage: not checked beyond OpenAlex count of 10.

### Gaps
- No arXiv paper found that measures Braket queue wait distributions from submitted tasks across devices and seasons. This reflects a handful of searches, not an exhaustive review.
- No paper found that studies execution-window drift (windows moving over weeks). The user's observation appears unaddressed, but it is a short note, not an answer to anyone's stated question.

---

## Key question 2: Cost and resource estimation (measured billing)

### Takeaway
The best-matched work is very recent (Dec 2026) and uses billed data for single circuits only, leaving batching unevaluated; older and 2026 training-cost figures for Braket are list-price extrapolations.

### Cited Findings

#### C1. arXiv:2612.25351 - "Quantum FinOps: A Working Definition and Capability Map from Quantum Execution Cost" - Debojyoti Mahapatra, Debayan Bhattacharya, Erkki Räsänen (2026). Read: HTML.
- 250 single-circuit jobs on IBM Fez, IQM Garnet (IQM's own access, credits per second) and Rigetti Cepheus (via Open Quantum), plus one Braket QPU task and two simulator tasks. — [arXiv HTML](https://arxiv.org/html/2612.25351)
- Sec. VII: circuit batching "remains unevaluated in our study"; "Empirically inferred billing rules require reassessment when providers modify their pricing or billing policies." Sec. VIII: "The empirical evidence is limited to one backend per service and single-circuit jobs of up to 15 qubits and 2,000 shots." — [arXiv HTML](https://arxiv.org/html/2612.25351)
- Sec. VII: the capability map "also requires evaluation with organizations executing paid quantum workloads." — [arXiv HTML](https://arxiv.org/html/2612.25351)

#### C2. arXiv:2211.15631 - "Benchmarking simulated and physical quantum processing units using quantum and hybrid algorithms" - Mohammad Kordzanganeh, Markus Buchberger, Basil Kyriacou, Maxim Povolotskii, Wilhelm Fischer, Andrii Kurkin, Wilfrid Somogyi, Asel Sagingalieva, Markus Pflitsch, Alexey Melnikov (2022). Read: HTML.
- Braket training cost table: about $16.75k at 2 qubits for Rigetti Aspen-M2 and OQC Lucy, about $515k for IonQ Harmony; main text gives about $1000 for a two-qubit QNN, inconsistent with the table. Devices include the retired Aspen-M2 and Harmony. — [arXiv HTML](https://arxiv.org/html/2211.15631)

#### C3. arXiv:2601.14036 - "Evaluating state-of-the-art cloud quantum computers for quantum neural networks in gravitational waves data analysis" - Maria-Catalina Isfan, Laurentiu-Ioan Caramete, Ana Caramete (2026). Read: HTML.
- Estimates about $58,000 (abstract: about $60,000) on Braket for the small QNN, from list prices at 2,500 shots per task; no measured billing; on IQM Garnet only the feature map ran, due to a version conflict. — [arXiv HTML](https://arxiv.org/html/2601.14036)

#### C4. arXiv:2611.16365 - "Training quantum neural networks one job at a time" - Muhammad Faryad, Rabab Alomairy (2026). Read: abs and HTML.
- Batched parameter-shift versus SPSA per job, three runs on ibm_fez, 6 and 8 qubits. — [arXiv abs](https://arxiv.org/abs/2611.16365)
- "all runs used job mode on one device"; of the comparison, "It should be measured again for other execution environments." A 2,336-row job was metered at 9 s. — [arXiv HTML](https://arxiv.org/html/2611.16365)

#### C5. arXiv:2609.13669 - "Batched optimizers for QAOA on remote quantum computers" - Muhammad Faryad (2026). Read: HTML.
- Evidence limited to "six starts on one instance, one device and one day"; IBM only; round trips median 14-19 s with a long tail (one wait 236 s). — [arXiv HTML](https://arxiv.org/html/2609.13669)

#### C6. arXiv:2202.13239 - "QOC: Quantum On-Chip Training with Parameter Shift and Gradient Pruning" - Hanrui Wang, Zirui Li, Jiaqi Gu, Yongshan Ding, David Z. Pan, Song Han (DAC 2022). Abstract only.
- On-chip parameter-shift training on five real machines; hardware noise makes naive gradients low-fidelity; proposes pruning small-magnitude gradients, which have larger relative errors. — [arXiv abs](https://arxiv.org/abs/2202.13239)

### Inferences

**C1 - fit: high.** Why: this project has Braket per-task plus per-shot billing for program sets (batching, which C1 did not evaluate), agreement to the cent across 138 tasks, and a second route for Garnet and Cepheus. Smallest test: stored records only; express each call in the paper's proposed billing record and report predicted, SDK-tracker and AWS estimate. Include the simulator's per-circuit 3 s minimum, which parallels their "rounding dominates short jobs" finding. For: batching reduces the task-fee share as expected and billing is predictable from public prices; against: any mismatch between tracker and bill (the record says none once the billing unit was known). Later: paper is days old; no follow-up found.

**C2 - fit: high (for a cost check, not a device replication).** The devices are retired, so the fidelity results cannot be re-run; the testable claim is that QNN training on Braket QPUs costs thousands of dollars or more. Smallest test: stored billing plus arithmetic: cost per forward pass and per parameter-shift gradient with and without program sets. For: measured cost times the implied step count lands in the same order of magnitude; against: program sets cut it by a large factor (task fees vanish, shot fees do not). State shot counts explicitly, since shot fees dominate. Later: C3 repeats the same kind of estimate; no measured-bill check found (citing papers not screened).

**C3 - fit: high as a comment, low as a replication.** Stored records; recompute their workload with measured Braket billing and program sets. 2,500 shots per task at $0.00145 is $3.63 per circuit on Garnet, so batching removes only the $0.30 part; their order of magnitude may well survive. For/against: state whichever results. Later: none found (OpenAlex shows 3 citations, not screened).

**C4 - fit: medium.** A different execution environment is exactly what is asked. Their scale (thousands of rows per job) is unaffordable per shot: 2,336 circuits at 100 shots is about $99 per job on Cepheus before task fees. Smallest feasible version: a 4-qubit parameter-shift stencil in one program set (100 circuits x 200 shots = $8.80 on Cepheus), measure round trip and bill, and state what a per-job optimisation argument becomes when billing is per shot rather than per metered second. For: round trip dominates so batching wins in wall-clock; against: per-shot billing removes the cost advantage of large batches, favouring SPSA. Later: paper is six weeks old.

**C5 - fit: medium-low.** Same logic; only the round-trip observation is cheap, and stored records partly give it.

**C6 - fit: medium-low.** The one stored parameter-shift gradient per vendor can show whether relative error is larger for small-magnitude components against SV1. For: it is; against: no dependence. With one gradient per device this is illustration only. Later: widely followed up (not screened).

### Gaps
- No paper found that validates cloud cost models against AWS billing for variational workloads at more than single-task scale.

---

## Key question 3: Reproducibility and stability across days, devices and calibrations

### Takeaway
Recent papers explicitly ask for cross-vendor, cross-session data (R3, R4, R5); the Dasgupta-Humble line supplies cheap metrics (Hellinger distance, device-characterisation bounds) validated so far on IBM data.

### Cited Findings

#### R1. arXiv:2105.09472 - "Stability of noisy quantum computing devices" - Samudra Dasgupta, Travis S. Humble (2021; later ACM TQC 2024 as "Impact of Unreliable Devices on Stability of Quantum Computations"). Abstract-level only.
- Hellinger-distance stability metrics; 22 months of measurements show large fluctuations. — [arXiv abs](https://arxiv.org/abs/2105.09472)
- The published version bounds stability of 5-qubit Bernstein-Vazirani using simulation with IBM washington noise data (Jan 2022 to Apr 2023). — [OpenAlex record](https://openalex.org/W4401090690)

#### R2. arXiv:2204.01529 - "Characterizing the Reproducibility of Noisy Quantum Circuits" - Samudra Dasgupta, Travis S. Humble (Entropy 2022). Abstract only.
- Device characterisation metrics give an analytic upper bound on run-to-run Hellinger variability; tested on single-qubit circuits on a superconducting transmon processor. — [arXiv abs](https://arxiv.org/abs/2204.01529)

#### R3. arXiv:2605.29872 - "Claim against Measurement: Statistical Artefacts in Quantum Error Mitigation Benchmarks" - Dominik Köster, Wolfgang Mauerer (2026). Read: HTML.
- ZNE drift study on IQM Euro-Q-Exa (147 time points, 30 runs each, 4,096 shots, scale factors 1, 3, 5) with checks on IBM. — [arXiv HTML](https://arxiv.org/html/2605.29872)
- "Drift patterns may differ on other devices, architectures, or time scales." "Cross-vendor studies are necessary for any generalisable claim." — [arXiv HTML](https://arxiv.org/html/2605.29872)

#### R4. arXiv:2612.15947 - "Calibration-Based Noisy Simulators versus Real Quantum Hardware Across Sessions" - Asif Mohammed Saad (2026). Read: HTML.
- 12 circuits (GHZ, Bernstein-Vazirani, Grover, QFT round trip; 3-8 qubits), 7 sessions, ibm_marrakesh, ibm_kingston, IQM Garnet (2,048 shots); simulator over-predicts fidelity by about 0.085-0.114 on average; calibration-only estimated success probability predicts nearly as well as the full simulator. — [arXiv HTML](https://arxiv.org/html/2612.15947)
- Limitations: "The study covers seven sessions over five weeks on three specific devices"; "Calibration was captured at submission, not at execution"; one transpilation setting. — [arXiv HTML](https://arxiv.org/html/2612.15947)

#### R5. arXiv:2607.20377 - "Statevector-to-Hardware Reconstruction of a Four-Qubit ZZ Quantum Kernel: A Single-Backend Case Study of Three Execution Jobs" - Rostyslav Sipakov (2026). Read: HTML.
- ibm_fez only, 300 pair circuits per job at 1,024 shots; off-diagonal RMSE 0.0878 baseline, 0.0427 with twirling; defers causal claims to future work including replicated jobs and "cross-device execution" (paraphrased list). — [arXiv HTML](https://arxiv.org/html/2607.20377)

#### R6. arXiv:2607.08348 - "Works on my QPU: Reproducibility in Quantum Computing Research" - Dominik Köster, Maja Franz, Benjamin Zec, Nicole Hoess, Ralf Ramsauer, Wolfgang Mauerer (2026). Read: HTML.
- Screens nearly 5,000 papers; recommends preserving raw measurement data plus metadata to rebuild post-processing, and execution logs and calibration snapshots where hardware is needed. — [arXiv HTML](https://arxiv.org/html/2607.08348)

#### R7. arXiv:2608.08272 - "Toward Standardized Quantum Provenance: A Cross-Provider Analysis, Unified API, and Reference Prototype" - Jouni Peltonen, Vlad Stirbu, Tommi Mikkonen, Cesare Pautasso (2026). Read: HTML, first ~100k characters (threats-to-validity and future-work sections not read).
- Braket does not link a job to the calibration in force at execution (Sec. 3.3); the analysis establishes documented fields, not that they are populated (Sec. 5.3.1). — [arXiv HTML](https://arxiv.org/html/2608.08272)

### Inferences

**R1 - fit: medium.** Protocol: repeat one fixed circuit set on several days and compute Hellinger distances. Smallest: one 5-qubit Bernstein-Vazirani circuit plus readout checks, 1,000 shots, 5 days (about $0.75 per day on Cepheus including the task fee). For: day-to-day distances above the shot-noise floor and above their tolerance; against: stable within tolerance. Five days versus their 16-22 months is a snapshot. Later: authors' 2024 journal version; R3/R4 add 2026 data; no Rigetti Cepheus version found.

**R2 - fit: medium-high.** A sharp, falsifiable bound on non-IBM hardware. Smallest: single-qubit circuits of a few depths on 4 qubits of each device, 1,000 shots, 3 days (20-40 circuits, about $9-17 per day on Cepheus at 20-40 x 1,000 shots). Stored raw counts help only where the identical circuit was run twice. For: observed distance stays under the calibration-derived bound; against: violations. The user's finding that published calibration under-predicted 4-qubit error suggests the bound may fail, but that is a different quantity (error versus ideal, not run-to-run variability). Later: citing papers not screened.

**R3 - fit: medium-high.** Smallest: their 2-qubit Trotter circuit, scale factors 1/3/5, 5 repeats at 1,000 shots = 15,000 shots, about $6.70 per time point on Cepheus in one program set; 6-10 time points over 2-3 days, $40-67. Folding must survive compilation (use verbatim). For: ZNE improvement factor swings several-fold between time points on Cepheus; against: stable. 10 points versus their 147 limits this to "drift of this size does / does not appear". Later: no cross-vendor follow-up found; paper is recent.

**R4 - fit: high.** Same question this project has already seen an instance of (calibration under-predicting error on both devices), and it names the gap: other processors, and calibration at execution time. Adds Cepheus. Smallest: their 12 circuits at 1,000 shots = $5.40 per session on Cepheus, $17.70 on Garnet; 3-5 Cepheus sessions $16-27. Stored records: compare calibration-predicted success with observed for the 4-qubit circuits now, at zero cost. For: over-prediction of similar size (about 0.1) on Cepheus, growing with two-qubit count; against: unbiased or under-predicting simulator. Later: paper is days old.

**R5 - fit: medium.** 4 qubits, matching the demonstrated setup. Smallest: a 100-pair subset at 500 shots = 50,000 shots, about $21.55 on Cepheus (full 300 at 1,024 is about $131, too much). For: baseline RMSE of similar size to 0.088 and well above shot noise; against: markedly different. Exact replication needs their data windows; check availability. Twirling would have to be hand-built on Braket. Later: none found.

**R6, R7 - fit: low-medium.** Nothing to measure; the record set is a worked example of the recommended contents (raw counts, compiled circuits, calibration, costs). For R7, run their schema over the stored records and list which fields Braket could not supply. Later: prototype exists on Zenodo per OpenAlex listing.

### Gaps
- Senapati et al., "Towards Redefining the Reproducibility in Quantum Computing" (QCE 2023), finds test accuracy correlates with calibration features in daily QML runs ([PNNL listing](https://www.pnnl.gov/publications/towards-redefining-reproducibility-quantum-computing-data-analysis-approach-nisq)). No arXiv version found, so it is not listed as a main entry.

---

## Key question 4: Cross-platform and application-oriented benchmarks

### Takeaway
The obvious "Cepheus is missing" gap is already closed (Metriq's data repository holds Cepheus results from July-August 2026), so what remains is temporal repetition, different placements, and protocols not yet run across this device pair.

### Cited Findings

#### B1. arXiv:2611.14114 - "Cross-Platform Benchmarking of GHZ-State Generation in Quantum Processors via Cloud Services" - Sergio Hernández, Unai Aseguinolaza, David Aguirre, Marta Gili, Joseba Hernández, Guillermo Valverde, Uxue Ballarin Manso, Uxue Auzmendi, Iker Pastor, Pablo García Bringas, Ane Blázquez García, Rubén Peña, Mikel Sanz (2026). Read: HTML.
- Largest passing size N*: Cepheus-1 = 4 (default), 3 with manually chosen qubits; IQM Garnet = 13. "Each size was measured once, at a single date per device." — [arXiv HTML](https://arxiv.org/html/2611.14114)
- "repeating the benchmark several times, and on different days, would allow reporting a distribution" (Sec. 7.1); "Future work will repeat the measurements over time to quantify temporal variability" (Sec. 8); "budget restrictions have limited this analysis". Repeats (Appendix C) covered three IBM processors only. — [arXiv HTML](https://arxiv.org/html/2611.14114)

#### B2. arXiv:2603.08680 - "Metriq: A Collaborative Platform for Benchmarking Quantum Computers" - Alessandro Cosentino, Changhao Li, Vincent Russo, Bradley A. Chase, Tom Lubinski, Siyuan Niu, Neer Patel, Nathan Shammah, William J. Zeng (2026). Read: HTML, first 200k of 320k characters.
- Paper's tables: Rigetti Ankaa-3, IQM Garnet and Emerald via Braket; mirror circuits use 10 circuits x 1,000 shots per point; no repeated runs described. — [arXiv HTML](https://arxiv.org/html/2603.08680)
- The live data repository contains Cepheus-1-108Q results (WIT, QML kernel, LR-QAOA, BSEQ, EPLG, mirror circuits, QFT; files dated 2026-07-15 to 2026-08-05) and Garnet results to 2026-09-09. Checked via the GitHub file tree on 2026-12-25. — [metriq-data](https://github.com/unitaryfoundation/metriq-data)

#### B3. arXiv:2601.05286 - "Investigation of Hardware Architecture Effects on Quantum Algorithm Performance: A Comparative Hardware Study" - Askar Oralkhan, Temirlan Zhaxalykov (2026). Read: HTML.
- IonQ Aria-1/Forte-1, IQM Garnet, Rigetti Ankaa-3 via Braket, 100 shots, Sept 2025; "Our measurements do not separate the contributions of connectivity, routing, and gate error to this difference"; Ankaa-3 retired before a corrected Grover run. — [arXiv HTML](https://arxiv.org/html/2601.05286)

#### B4. arXiv:2107.11387 - "Cross-Platform Comparison of Arbitrary Quantum Computations" - Daiwei Zhu, Ze-Pei Cian, Crystal Noel et al. (2021). Abstract only.
- Proposes and demonstrates comparing different computers on the same circuit using randomized and correlated measurements. — [arXiv abs](https://arxiv.org/abs/2107.11387)

#### B5. arXiv:1909.01282 - "Cross-Platform Verification of Intermediate Scale Quantum Devices" - Andreas Elben, Benoît Vermersch, Rick van Bijnen et al. (2019; PRL 2020). Abstract only.
- Protocol for cross-platform state fidelity from local randomized measurements. — [arXiv abs](https://arxiv.org/abs/1909.01282)

#### B6. arXiv:2008.11294 - "Measuring the Capabilities of Quantum Computers" - Timothy Proctor, Kenneth Rudinger, Kevin Young, Erik Nielsen, Robin Blume-Kohout (2020; Nature Physics 2022). Abstract only.
- On twelve processors, structured programs fail at sizes up to an order of magnitude earlier than disordered ones; random-program error metrics do not predict useful-program performance. — [arXiv abs](https://arxiv.org/abs/2008.11294)

#### B7. arXiv:2502.06717 - "A Review and Collection of Metrics and Benchmarks for Quantum Computers: definitions, methodologies and software" - Deep Lall, Abhishek Agarwal, Weixi Zhang et al. (2025). Read: HTML in two parts (tool summaries of the outlook).
- "speed metrics and stability metrics are much less developed"; calls for "agreement on what data and software should be reported together with a metric value"; recommends reporting start and end times of each measurement (M7). — [arXiv HTML](https://arxiv.org/html/2502.06717)

Related, not numbered: Lubinski et al., arXiv:2110.03137, "Application-Oriented Performance Benchmarks for Quantum Computing" (abstract only; no stated open question that this project's setup answers) — [arXiv abs](https://arxiv.org/abs/2110.03137). Lorenz et al., arXiv:2503.04905, "Systematic benchmarking of quantum computers: status and recommendations", recommends including queue times and cloud front-end overheads (Sec. V-D) — [arXiv HTML](https://arxiv.org/html/2503.04905).

### Inferences

**B1 - fit: high.** The clearest "please repeat on other days" request, on this project's two devices, at sizes that are cheap for Cepheus. Smallest: N = 2..5 on Cepheus; at most 4+8+16+32 = 60 distinct stabilizer circuits, about 2,952 outcomes per size = 11,808 shots, about $5.30 per day; 4-5 days about $25. Garnet's boundary at N=13 is affordable only as a few sizes around it (not costed). Equal shots over all stabilizers differs from their sampled estimator, so state the change. Also reproduce their pass criterion exactly from the paper. For: N* = 4 (or a narrow distribution); against: N* moves by 2 or more across days, which would undercut single-date rankings. Later: paper is about six weeks old, one citing work, not a repeat on Cepheus as far as seen.

**B2 - fit: medium.** Not a missing-device gap any more. Remaining: the same Metriq benchmark on a later date (mirror circuits 8 qubits, 10 x 1,000 = about $4.55 on Cepheus) and contribute to the repository. For: score within uncertainty of the August entry; against: a shift larger than shot noise. BSEQ and EPLG cover many device pairs or 30k shots (roughly $12-30). Later: repository still growing.

**B3 - fit: medium-high.** Conclusions rest on a retired Rigetti device and 100 shots. Smallest: their Bell/GHZ/QFT circuits on Cepheus with 500-1,000 shots, about 10-20 circuits, $5-9; compare with their Garnet numbers, and Metriq/B1 for context. For: the Garnet-over-Rigetti ordering persists; against: it reverses on Cepheus. Get circuit definitions from the paper first. Later: B1 and B2 already give Cepheus-versus-Garnet evidence on other workloads, lowering novelty.

**B4/B5 - fit: medium.** I found no run of randomized-measurement cross-platform fidelity between Cepheus and Garnet, but that rests on one search, so do not claim "never run". Smallest: a 4-qubit state from the stored circuit family, 50 random product bases x 200 shots = $4.55 on Cepheus, $14.80 on Garnet, one program set each. For: cross-platform fidelity consistent with each device's simulator fidelity; against: two devices agreeing more with each other than with ideal (shared error structure), or disagreeing despite similar scores.

**B6 - fit: medium-low.** Mirror-circuit versus structured-circuit comparison at 4-5 qubits (about $10) is possible, but the claim is well established at larger sizes and Metriq already has mirror data.

**B7 - fit: low-medium.** No experiment needed; the records meet the reporting recommendation and could illustrate a stability metric. Too broad to "answer".

### Gaps
- Could not read Lall et al.'s outlook verbatim in full.
- Did not check citing papers of B4-B6 or of Lubinski et al.

---

## Key question 5: Calibration staleness and noise-aware qubit selection

### Takeaway
The strongest claims that noise-aware mapping gains little, or that calibration history helps, were tested on IBM; one authors' group explicitly plans other platforms.

### Cited Findings

#### P1. arXiv:2507.01195 - "Revisiting Noise-adaptive Transpilation in Quantum Computing: How Much Impact Does it Have?" - Yuqian Huo, Jinbiao Wei, Christopher Kverne, Mayur Akewar, Janki Bhimani, Tirthak Patel (ICCAD 2025). Read: HTML.
- IBM 127-qubit Eagle only: random initial mapping gives comparable average fidelity with less variability; time since calibration shows no significant correlation; one-time compilation stayed stable over 72 hours. No non-IBM testing is discussed. — [arXiv HTML](https://arxiv.org/html/2507.01195v2)

#### P2. arXiv:2407.21462 - "On the use of calibration data in error-aware compilation techniques for NISQ devices" - Handy Kurniawan, Laura Rodríguez-Soriano, Daniele Cuomo, Carmen G. Almudever, Francisco García-Herrero (QCE 2024). Read: HTML. (OpenAlex lists the second author as Laura Juliana Pachón Rodríguez.)
- IBM Perth and Brisbane; averaged historical calibration beats latest-only; "we will examine the impact of applying these techniques to other quantum computing platforms." — [arXiv HTML](https://arxiv.org/html/2407.21462v1)
- 35 citations (25 in 2026). — [OpenAlex](https://openalex.org/W4406261426)

#### P3. arXiv:2601.19635 - "DynQ: A Dynamic Topology-Agnostic Quantum Virtual Machine via Quality-Weighted Community Detection" - Shusen Liu, Pascal Jahan Elahi, Ugo Varetto (2026). Read: HTML.
- Calibration-weighted region selection; Rigetti validation on Ankaa-3 via Braket, run/day count not stated; limitation: region discovery "currently operates offline against calibration snapshots". — [arXiv HTML](https://arxiv.org/html/2601.19635)

### Inferences

**P1 - fit: medium-high.** Cepheus has many possible 4-qubit placements and a published calibration. Smallest: the stored 4-qubit circuit (and one deeper one) on 10 placements (5 calibration-best, 5 random) x 1,000 shots, verbatim compilation: 20 circuits, 20,000 shots, about $8.80 per day; 3 days about $26. For their claim: random placements match calibration-best on average; against: calibration-best wins beyond shot noise, or the ranking persists across days. Ten placements is small; report it as such. Later: B1's Cepheus manual placement did not beat default compilation, which is one supporting data point; nothing systematic on Cepheus found.

**P2 - fit: medium.** Same placements run, with one extra arm choosing qubits from averaged past calibration. Needs a calibration history: check how many snapshots are stored; if only those at submission times, start collecting (reading device properties is free of QPU charges). For: history-based choice beats latest; against: no difference. Later: not screened across 35 citing works.

**P3 - fit: low-medium.** Retired device; only the region-scoring heuristic on small circuits could be probed, which P1's experiment already covers.

### Gaps
- No paper found that tests noise-aware placement on Cepheus or Garnet across several days; search was limited (one OpenAlex full-text query returned four hits).
- Citing papers of P1 and P3 were not checked.

### Cross-cutting notes on what not to claim (my judgment)
- Ten paid calls are anecdotes. They can support counter-examples ("this happened"), worked cost examples and reproducible records, not rates, distributions or device rankings.
- Several matched papers are December 2026 preprints (C1, R4); contacting authors or posting a short data note is more useful than a standalone replication, and both may change in later versions.
- arXiv:2612.08831 (Kim, Yeom, Son; quantum PUFs on Cepheus and IonQ; asks for repeats to get run-to-run spread — [arXiv HTML](https://arxiv.org/html/2612.08831)) was read and left out as outside this subtopic.
