# analysis/

Free, offline re-analyses of data this repository already holds, made after
`v0.1.0`. Nothing here submits a task or needs an AWS account. The write-up is
[`docs/reanalysis-2026-12-25.md`](../docs/reanalysis-2026-12-25.md); this file
says how to run each script and which output holds which numbers.

These are one-off analysis scripts, not part of the `qmlsurvey` package. They
read `results/phase3` and `results/phase4` and import
`scripts/analyse_task_details.py`.

## Setup

```
pip install -e .[dev,braket]
```

That brings in numpy, scipy (through scikit-learn) and the Braket SDK, which is
all the scripts need. The outputs stored here were made with Python 3.13.5,
numpy 2.5.3 and scipy 1.18.1 on one Windows laptop, with one BLAS thread.

Every script is seeded. Run again on that machine on 2026-12-25, each
reproduced its stored output number for number. On another machine or BLAS
build, expect differences in the last digits of the fitted values.

## 2026-12-25-stored-counts/

Run from the repository root; `.` is the repo root argument.

| command | output | sections of the write-up | time on the laptop |
|---|---|---|---|
| `python analysis/2026-12-25-stored-counts/fastsim.py .` | prints only | G (check against the Braket SDK's simulator) | 1 min |
| `python analysis/2026-12-25-stored-counts/white_noise_test.py . OUT/white_noise_test.json` | `white_noise_test.json` | E | 1 to 5 min |
| `python analysis/2026-12-25-stored-counts/forward_pass_tests.py . OUT/forward_pass_tests.json` | `forward_pass_tests.json` | B, C | seconds |
| `python analysis/2026-12-25-stored-counts/gradient_tests.py . OUT/white_noise_test.json OUT/gradient_tests.json` | `gradient_tests.json` | F | under a minute |
| `python analysis/2026-12-25-stored-counts/coherent_fit.py . OUT/coherent_fit_rigetti_cepheus_gradient.json "rigetti_cepheus gradient"` | `coherent_fit_rigetti_cepheus_gradient.json` | H (single start; readout models; Jacobians) | 2 to 4 min |
| the same with `"iqm_garnet gradient"` | `coherent_fit_iqm_garnet_gradient.json` | H | 2 to 4 min |
| `COHERENT_FIT_SKIP_COHERENT=1 python analysis/2026-12-25-stored-counts/coherent_fit.py . OUT/coherent_fit_rigetti_cepheus_forward.json "rigetti_cepheus forward"` | `coherent_fit_rigetti_cepheus_forward.json` | H (forward columns) | under a minute |
| the same with `"iqm_garnet forward"` | `coherent_fit_iqm_garnet_forward.json` | H | under a minute |
| `python analysis/2026-12-25-stored-counts/coherent_multistart.py . OUT/multistart_cepheus_cz_phase.json cepheus "scale + cz phase"` | `multistart_cepheus_cz_phase.json` | H (coherent rows of the first table) | 1 to 6 min each |
| the same for `garnet` and for `"scale + local phase"`, `"scale + over-rotation"`, `"scale + all coherent"` | `multistart_<device>_<model>.json` (8 files) | H | |
| `python analysis/2026-12-25-stored-counts/published_asymmetry_test.py . OUT/published_asymmetry_test.json` | `published_asymmetry_test.json` | H (Garnet's published readout rates) | seconds |

`OUT` is any directory; write somewhere else than this folder if you want to
compare with the stored files. `gradient_tests.py` reads the fitted factors
from `white_noise_test.json`, so run that first.

Which file a number in section H comes from:

- the four coherent rows of the first table are the multi-start results
  (`multistart_*.json`, field `held_out_minus_scale`). The single-start values
  in `coherent_fit_*_gradient.json` agree for the three single-family models.
  For the model with all twelve coherent terms on Cepheus the single start
  stops at a lesser optimum (-12.5 held out); the best of nine starts gives
  -41.2, and that is the figure in the table;
- every other row, and the Jacobian table, come from `coherent_fit_*.json`
  (`models.<name>.held_out_minus_scale`, `jacobian.models.<name>`).

`fastsim.py` is the numpy density-matrix simulator the others use, and
`coherent_fit.py` holds the batch simulator with the extra error terms. Both
check themselves against a reference on every run (section G of the write-up);
`tests/test_analysis_scripts.py` repeats the `fastsim` check in CI.

## 2026-12-25-queue-stall/

These read one file of a public dataset, which is not stored here:

V. Sochat, "Quantum vendor queue observations: minute-resolution queue depth,
pending jobs, and advertised wait across Braket, IBM, and IonQ", Zenodo,
2026-12-20, DOI [10.5281/zenodo.25464689](https://doi.org/10.5281/zenodo.25464689),
CC-BY-4.0.

Download `braket.csv.gz` from that record into
`analysis/2026-12-25-queue-stall/data/` (the folder is git-ignored). The copy
used here: 1,704,828 bytes, MD5 `b0851e0b3e74e1fc0b22930aecc0d810` (the
checksum Zenodo lists), SHA-256
`8245a16e037bbc11553b98fafd2b42a5665e4950f75eea560468f79b079c331f`.

Run from `analysis/2026-12-25-queue-stall/`:

| command | output | what it gives |
|---|---|---|
| `python stalls.py data/braket.csv.gz stalls.json` | `stalls.json`, and a printed summary | the stall table of section A |
| `python rule.py data/braket.csv.gz` | prints only | the time-to-next-fall table of section A |
| `python falls.py data/braket.csv.gz 2026-12-13T16:00 2026-12-14T07:40` | prints only | every fall of the Cepheus queue on the night of the first task, and the status spans |
| `python cepheus_window.py data/braket.csv.gz 2026-12-13T15:55 2026-12-14T07:40 30` | prints only | the Cepheus samples of that night, thinned |

## What is not here

The logs of the original runs (they repeat the JSON files and carry local
paths), and the dataset file above.
