"""Free, offline test: do the stored hardware counts look like global white noise?

Reads the raw counts already in `results/phase3` and `results/phase4` and
compares, per task group, five descriptions of what the device returned:

  ideal      the exact distribution of the submitted circuit
  wn         f * ideal + (1 - f) * uniform             (one number f per group)
  wn_ro      the same, followed by the published readout bit flips
  loc1       the repository's calibration model (local depolarizing per pulse
             and per cz, readout bit flip), as published
  loc        the same with every gate error multiplied by one fitted factor

and one check that needs no model: how much of each Z-string expectation
value survives, by the weight of the string. Global white noise shrinks every
string by the same factor; noise that acts qubit by qubit shrinks a string of
weight w roughly as the w-th power.

No AWS access, no paid call. Usage:

    python white_noise_test.py <repo root> <output json>
"""

from __future__ import annotations

import glob
import itertools
import json
import os
import sys
import time
from pathlib import Path

# The matrices here are 16 x 16, so extra BLAS threads only add overhead. Set before numpy loads.
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_k, "2")

import numpy as np  # noqa: E402

REPO = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyse_task_details as atd  # noqa: E402
import fastsim  # noqa: E402

N = 4
DIM = 2**N
BITS = np.array([[int(ch) for ch in format(k, f"0{N}b")] for k in range(DIM)])
SUBSETS = [s for w in range(1, N + 1) for s in itertools.combinations(range(N), w)]
# SIGN[string, outcome]: the sign of each of the 15 Z-strings on each of the 16 outcomes
SIGN = np.array([np.prod(1 - 2 * BITS[:, list(s)], axis=1) for s in SUBSETS], dtype=float)
WEIGHT = np.array([len(s) for s in SUBSETS])
FACTORS = np.arange(0.25, 4.001, 0.125)
FGRID = np.linspace(0.0, 1.0, 401)
EPS = 1e-12
RNG = np.random.default_rng(20261225)
B_GOF = 400
B_SE = 1000


def cal_noise(det: dict) -> dict:
    """As `atd.calibration_noise`, but ignores calibrated qubits the task did not use."""
    wire_of = {int(q): int(w) for w, q in det["physical_qubit_of_wire"].items()}
    cal = det["calibration"]
    one, readout, two = {}, {}, {}
    for q, props in cal["qubits"].items():
        if int(q) in wire_of:
            w = wire_of[int(q)]
            one[w] = 1.5 * (1 - props["simultaneous_randomized_benchmarking"])
            readout[w] = 1 - props["readout"]
    for pair, gates in cal["pairs"].items():
        a, b = (int(x) for x in pair.split("-"))
        if a in wire_of and b in wire_of:
            two[frozenset((wire_of[a], wire_of[b]))] = 1.25 * (1 - gates["CZ"])
    if len(one) != N:
        raise ValueError(f"calibration covers wires {sorted(one)}, need {N}")
    return {
        "depolarizing_per_rx": one,
        "two_qubit_depolarizing_per_cz": two,
        "readout_bitflip": readout,
    }


def scaled(base: dict, factor: float) -> dict:
    return {
        "depolarizing_per_rx": {
            w: min(v * factor, 0.75) for w, v in base["depolarizing_per_rx"].items()
        },
        "two_qubit_depolarizing_per_cz": {
            k: min(v * factor, 0.9375) for k, v in base["two_qubit_depolarizing_per_cz"].items()
        },
        "readout_bitflip": base["readout_bitflip"],
    }


def readout_matrix(base: dict) -> np.ndarray:
    """Tensor product of symmetric bit flips, wire 0 most significant (the index order of `atd`)."""
    m = np.ones((1, 1))
    for w in range(N):
        e = base["readout_bitflip"][w]
        m = np.kron(m, np.array([[1 - e, e], [e, 1 - e]]))
    return m


def load_groups() -> list[dict]:
    groups = []
    for f in sorted(glob.glob(str(REPO / "results/phase3/**/*.task_details.json"), recursive=True)):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        n, shots = len(d["executables"]), d["executables"][0]["shots"]
        groups.append(
            {
                "label": f"{d['backend']} forward {n}x{shots} ({d['task']['created_utc'][:10]})",
                "backend": d["backend"],
                "circuits": [(d, i) for i in range(n)],
                "physical_qubits": [sorted(int(q) for q in d["physical_qubit_of_wire"].values())],
            }
        )
    for f in sorted(glob.glob(str(REPO / "results/phase4/gradient/*.gradient.tasks.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        circuits, qubits = [], []
        for t in d["tasks"]:
            det = dict(t)
            det["calibration"] = d["calibration"]
            circuits += [(det, i) for i in range(len(det["executables"]))]
            qubits.append(sorted(int(q) for q in det["physical_qubit_of_wire"].values()))
        shots = circuits[0][0]["executables"][0]["shots"]
        created = d["tasks"][0]["task"]["created_utc"][:10]
        groups.append(
            {
                "label": f"{d['backend']} gradient {len(circuits)}x{shots} ({created})",
                "backend": d["backend"],
                "circuits": circuits,
                "physical_qubits": qubits,
            }
        )
    return groups


def loglik(counts: np.ndarray, probs: np.ndarray) -> np.ndarray:
    """Sum over outcomes of counts * log(probs); broadcasting over leading axes."""
    return (counts * np.log(np.clip(probs, EPS, None))).sum(axis=-1)


def deviance(counts: np.ndarray, probs: np.ndarray) -> np.ndarray:
    """2 * sum c ln(c / (n p)), summed over circuits and outcomes (last two axes)."""
    n = counts.sum(axis=-1, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        term = np.where(counts > 0, counts * np.log(counts / (n * np.clip(probs, EPS, None))), 0.0)
    return 2 * term.sum(axis=(-1, -2))


def tv_mean(counts: np.ndarray, probs: np.ndarray) -> float:
    return float(
        (0.5 * np.abs(counts / counts.sum(axis=-1, keepdims=True) - probs).sum(axis=-1)).mean()
    )


def multinomial(probs: np.ndarray, shots: np.ndarray, reps: int) -> np.ndarray:
    """[reps, circuits, 16] counts drawn from `probs` [circuits, 16]."""
    p = np.clip(probs, 0, None)
    p = p / p.sum(axis=-1, keepdims=True)
    return np.stack(
        [RNG.multinomial(int(s), q, size=reps) for s, q in zip(shots, p)], axis=1
    ).astype(float)


def slopes(probs: np.ndarray, p_ideal: np.ndarray) -> dict[str, float]:
    """Least-squares slope through the origin of the value against the ideal value.

    `probs` may carry leading axes (bootstrap replicates). Keys w1..w4 are
    Z-strings by weight; `top` is the probability, above uniform, of the
    outcome the ideal circuit makes most likely.
    """
    e, ei = probs @ SIGN.T, p_ideal @ SIGN.T
    out = {}
    for w in range(1, N + 1):
        m = WEIGHT == w
        x, y = ei[..., m], e[..., m]
        out[f"w{w}"] = (x * y).sum(axis=(-1, -2)) / (x * x).sum(axis=(-1, -2))
    k = p_ideal.argmax(axis=-1)
    x = np.take_along_axis(p_ideal, k[:, None], axis=-1)[:, 0] - 1 / DIM
    y = (
        np.take_along_axis(probs, np.broadcast_to(k[:, None], probs.shape[:-1] + (1,)), axis=-1)[
            ..., 0
        ]
        - 1 / DIM
    )
    out["top"] = (x * y).sum(axis=-1) / (x * x).sum()
    return out


def analyse_group(group: dict) -> dict:
    t0 = time.time()
    p_ideal, counts, p_loc, ro_ideal, ro_uniform = [], [], [], [], []
    cache: dict[int, tuple[dict, np.ndarray]] = {}
    for det, i in group["circuits"]:
        if id(det) not in cache:
            base = cal_noise(det)
            cache[id(det)] = (base, readout_matrix(base))
        base, r = cache[id(det)]
        # fastsim: the same Braket circuit objects, simulated with numpy (checked against the SDK to 1e-15)
        pi = fastsim.Program(atd.submitted_circuit(det, i), N).probabilities()
        pc = fastsim.Program(atd.compiled_circuit(det, i), N).probabilities()
        if np.abs(pi - pc).max() > 1e-9:
            raise ValueError("compiled circuit differs from the submitted one")
        ex = det["executables"][i]
        p_ideal.append(pi)
        counts.append([ex["counts"].get(format(k, f"0{N}b"), 0) for k in range(DIM)])
        noisy = fastsim.Program(atd.compiled_circuit(det, i, base), N)
        p_loc.append([noisy.probabilities(float(fac)) for fac in FACTORS])
        ro_ideal.append(r @ pi)
        ro_uniform.append(r @ np.full(DIM, 1 / DIM))
    p_ideal, counts = np.array(p_ideal), np.array(counts, dtype=float)
    p_loc = np.clip(np.array(p_loc), EPS, None)  # [circuits, factors, 16]
    p_loc = p_loc / p_loc.sum(axis=-1, keepdims=True)
    ro_ideal, ro_uniform = np.array(ro_ideal), np.array(ro_uniform)
    shots = counts.sum(axis=-1)
    uniform = np.full_like(p_ideal, 1 / DIM)

    # Families on the f grid: [f, circuits, 16]
    fam_wn = FGRID[:, None, None] * p_ideal + (1 - FGRID[:, None, None]) * uniform
    fam_ro = FGRID[:, None, None] * ro_ideal + (1 - FGRID[:, None, None]) * ro_uniform
    log_wn, log_ro = np.log(np.clip(fam_wn, EPS, None)), np.log(np.clip(fam_ro, EPS, None))
    log_loc = np.log(p_loc).transpose(1, 0, 2)  # [factors, circuits, 16]

    def fit_global(c: np.ndarray, logfam: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Best grid index and its log-likelihood; `c` is [..., circuits, 16]."""
        ll = np.einsum("...ck,fck->...f", c, logfam)
        return ll.argmax(axis=-1), ll.max(axis=-1)

    def fit_per_circuit(c: np.ndarray, logfam: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ll = np.einsum("...ck,fck->...cf", c, logfam)
        return ll.argmax(axis=-1), ll.max(axis=-1).sum(axis=-1)

    def gof(best_probs: np.ndarray, logfam: np.ndarray, fam: np.ndarray) -> float:
        """Parametric bootstrap p-value of the deviance, refitting the one parameter each time."""
        d_obs = float(deviance(counts, best_probs))
        sim = multinomial(best_probs, shots, B_GOF)
        idx, _ = fit_global(sim, logfam)
        d_sim = deviance(sim, fam[idx])
        return float((1 + (d_sim >= d_obs).sum()) / (B_GOF + 1))

    fits: dict[str, dict] = {}
    fits["ideal"] = {
        "loglik": float(loglik(counts, p_ideal).sum()),
        "tv_mean": tv_mean(counts, p_ideal),
    }
    for name, logfam, fam in (("wn", log_wn, fam_wn), ("wn_ro", log_ro, fam_ro)):
        idx, ll = fit_global(counts, logfam)
        best = fam[idx]
        fits[name] = {
            "f": float(FGRID[idx]),
            "loglik": float(ll),
            "deviance": float(deviance(counts, best)),
            "tv_mean": tv_mean(counts, best),
            "gof_p": gof(best, logfam, fam),
        }
    fam_loc = p_loc.transpose(1, 0, 2)
    idx, ll = fit_global(counts, log_loc)
    best_loc = fam_loc[idx]
    fits["loc"] = {
        "factor": float(FACTORS[idx]),
        "loglik": float(ll),
        "deviance": float(deviance(counts, best_loc)),
        "tv_mean": tv_mean(counts, best_loc),
        "gof_p": gof(best_loc, log_loc, fam_loc),
    }
    one = int(np.argmin(np.abs(FACTORS - 1.0)))
    fits["loc1"] = {
        "loglik": float(loglik(counts, fam_loc[one]).sum()),
        "deviance": float(deviance(counts, fam_loc[one])),
        "tv_mean": tv_mean(counts, fam_loc[one]),
    }

    # Does one f serve every circuit of the group? Likelihood ratio against one f per circuit.
    g_idx, g_ll = fit_global(counts, log_ro)
    c_idx, c_ll = fit_per_circuit(counts, log_ro)
    sim = multinomial(fam_ro[g_idx], shots, B_GOF)
    sg_idx, sg_ll = fit_global(sim, log_ro)
    sc_idx, sc_ll = fit_per_circuit(sim, log_ro)
    lrt_obs, lrt_sim = 2 * (c_ll - g_ll), 2 * (sc_ll - sg_ll)
    fits["wn_ro_per_circuit"] = {
        "f_mean": float(FGRID[c_idx].mean()),
        "f_sd": float(FGRID[c_idx].std(ddof=1)),
        "f_sd_if_one_f": float(FGRID[sc_idx].std(axis=-1, ddof=1).mean()),
        "f_min": float(FGRID[c_idx].min()),
        "f_max": float(FGRID[c_idx].max()),
        "lrt": float(lrt_obs),
        "lrt_null_mean": float(lrt_sim.mean()),
        "lrt_p": float((1 + (lrt_sim >= lrt_obs).sum()) / (B_GOF + 1)),
    }
    fits["saturated_loglik"] = float(loglik(counts, counts / shots[:, None]).sum())

    # Sampling floor for the total variation distance, at the best local model.
    fits["sampling_floor_tv"] = float(
        np.mean(
            0.5
            * np.abs(multinomial(best_loc, shots, 200) / shots[None, :, None] - best_loc).sum(
                axis=-1
            )
        )
    )

    p_dev = counts / shots[:, None]
    boot = multinomial(p_dev, shots, B_SE) / shots[None, :, None]
    s_dev, s_boot = slopes(p_dev, p_ideal), slopes(boot, p_ideal)
    table = {
        "device": {k: float(v) for k, v in s_dev.items()},
        "device_se": {k: float(np.std(v, ddof=1)) for k, v in s_boot.items()},
        "wn_ro": {k: float(v) for k, v in slopes(fam_ro[g_idx], p_ideal).items()},
        "loc": {k: float(v) for k, v in slopes(best_loc, p_ideal).items()},
        "loc1": {k: float(v) for k, v in slopes(fam_loc[one], p_ideal).items()},
    }
    # Effective exponent: 1 if a weight-w string shrinks like a weight-1 string, w if qubit by qubit.
    expo = {f"w{w}": float(np.log(s_dev[f"w{w}"]) / np.log(s_dev["w1"])) for w in (2, 3, 4)}
    expo_boot = {
        f"w{w}": np.log(np.clip(s_boot[f"w{w}"], 1e-6, None)) / np.log(s_boot["w1"])
        for w in (2, 3, 4)
    }
    ei = p_ideal @ SIGN.T
    return {
        "label": group["label"],
        "backend": group["backend"],
        "physical_qubits": group["physical_qubits"],
        "n_circuits": int(len(counts)),
        "shots_per_circuit": int(shots[0]),
        "fits": fits,
        "slopes": table,
        "weight_exponent": expo,
        "weight_exponent_se": {k: float(np.std(v, ddof=1)) for k, v in expo_boot.items()},
        "ideal_rms_by_weight": {
            f"w{w}": float(np.sqrt((ei[:, WEIGHT == w] ** 2).mean())) for w in range(1, N + 1)
        },
        "seconds": round(time.time() - t0, 1),
    }


def main() -> None:
    results = []
    for group in load_groups():
        r = analyse_group(group)
        results.append(r)
        f = r["fits"]
        print(f"\n== {r['label']}  qubits {r['physical_qubits']}  ({r['seconds']} s)")
        print(
            f"   log-likelihood: ideal {f['ideal']['loglik']:.1f} | wn {f['wn']['loglik']:.1f} (f={f['wn']['f']:.3f})"
            f" | wn+readout {f['wn_ro']['loglik']:.1f} (f={f['wn_ro']['f']:.3f})"
            f" | local x1 {f['loc1']['loglik']:.1f} | local fitted {f['loc']['loglik']:.1f}"
            f" (x{f['loc']['factor']:.3f}) | saturated {f['saturated_loglik']:.1f}"
        )
        print(
            f"   mean TV: wn+readout {f['wn_ro']['tv_mean']:.3f} | local fitted {f['loc']['tv_mean']:.3f}"
            f" | sampling floor {f['sampling_floor_tv']:.3f}"
        )
        print(
            f"   fit p-value: wn {f['wn']['gof_p']:.3f} | wn+readout {f['wn_ro']['gof_p']:.3f}"
            f" | local fitted {f['loc']['gof_p']:.3f}"
        )
        pc = f["wn_ro_per_circuit"]
        print(
            f"   one f per circuit: mean {pc['f_mean']:.3f}, sd {pc['f_sd']:.3f} (sampling alone {pc['f_sd_if_one_f']:.3f}),"
            f" range {pc['f_min']:.2f}-{pc['f_max']:.2f}, LRT {pc['lrt']:.1f} (null mean {pc['lrt_null_mean']:.1f}), p={pc['lrt_p']:.3f}"
        )
        s = r["slopes"]
        for row in ("device", "wn_ro", "loc", "loc1"):
            print(
                f"   kept fraction, {row:<7}: "
                + "  ".join(f"{k} {s[row][k]:.3f}" for k in ("w1", "w2", "w3", "w4", "top"))
            )
        print(
            "   device s.e.           : "
            + "  ".join(f"{k} {s['device_se'][k]:.3f}" for k in ("w1", "w2", "w3", "w4", "top"))
        )
        print(
            "   weight exponent (1 = white noise, w = qubit by qubit): "
            + "  ".join(
                f"{k} {r['weight_exponent'][k]:.2f}+-{r['weight_exponent_se'][k]:.2f}"
                for k in ("w2", "w3", "w4")
            )
        )
    OUT.write_text(
        json.dumps(
            {
                "factors": FACTORS.tolist(),
                "bootstrap": {"gof": B_GOF, "se": B_SE},
                "groups": results,
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
