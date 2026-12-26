"""Free, offline tests on the two stored 52-input hardware forward passes.

Uses only what the run records and their task-details files already hold: the
device's and the exact model's per-input <Z> values, the logits, and the raw
counts. No simulation, no AWS access, no paid call.

1. Is the device's <Z> a fixed linear map of the exact <Z>?  (QuantumNAT,
   arXiv:2110.11331, Theorem 3.1, and the batch normalisation built on it.)
   Three nested descriptions per device: one shrink factor for all qubits;
   one per qubit; one per qubit plus a constant offset per qubit. For each,
   chi-square per degree of freedom against sampling error.
2. Does normalising each qubit's outputs over the batch bring device and
   exact values together to within sampling error?
3. If noise only shrank the expectation values, which inputs would change
   class, and are those the ones that did?  (The per-input question of
   LaRose and Coyle, arXiv:2003.01695, in its simplest form.)

Usage:  python forward_pass_tests.py <repo root> <output json>
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np

REPO, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
RNG = np.random.default_rng(20261227)
B = 4000
N = 4
BITS = np.array([[int(ch) for ch in format(k, f"0{N}b")] for k in range(2**N)])
ZSIGN = (1 - 2 * BITS).astype(float)  # [16, 4]


def chi2(zd: np.ndarray, fit: np.ndarray, shots: int) -> np.ndarray:
    """Sum over inputs of squared residuals in sampling units, per qubit. Leading axes broadcast."""
    var = np.clip(1 - fit**2, 1 / shots, None) / shots
    return ((zd - fit) ** 2 / var).sum(axis=-2)


def fits(zd: np.ndarray, zi: np.ndarray) -> dict[str, np.ndarray]:
    """Least-squares fitted values for the three descriptions; zd may carry leading axes."""
    g_all = (zd * zi).sum(axis=(-1, -2), keepdims=True) / (zi * zi).sum()
    g_q = (zd * zi).sum(axis=-2, keepdims=True) / (zi * zi).sum(axis=0)
    zc, dc = zi - zi.mean(axis=0), zd - zd.mean(axis=-2, keepdims=True)
    g_a = (dc * zc).sum(axis=-2, keepdims=True) / (zc * zc).sum(axis=0)
    b_a = zd.mean(axis=-2, keepdims=True) - g_a * zi.mean(axis=0)
    return {
        "one factor": (g_all * zi, {"gamma": g_all[..., 0, 0]}),
        "factor per qubit": (g_q * zi, {"gamma": g_q[..., 0, :]}),
        "factor and offset per qubit": (
            g_a * zi + b_a,
            {"gamma": g_a[..., 0, :], "beta": b_a[..., 0, :]},
        ),
    }


def sample_z(mean: np.ndarray, shots: int, reps: int) -> np.ndarray:
    """Per-qubit binomial sampling around `mean` [inputs, 4]; qubits drawn independently."""
    p1 = np.clip((1 - mean) / 2, 0, 1)
    return 1 - 2 * RNG.binomial(shots, p1, size=(reps, *mean.shape)) / shots


def standardise(z: np.ndarray) -> np.ndarray:
    return (z - z.mean(axis=-2, keepdims=True)) / z.std(axis=-2, keepdims=True)


def analyse(record_path: Path) -> dict:
    rec = json.loads(record_path.read_text(encoding="utf-8"))
    det = json.loads(
        record_path.with_name(record_path.stem + ".task_details.json").read_text(encoding="utf-8")
    )
    fo, shots = rec["forward_only"], rec["shots"]
    zd, zi = np.array(fo["device_expvals"]), np.array(fo["reference_expvals"])
    counts = np.array(
        [
            [ex["counts"].get(format(k, f"0{N}b"), 0) for k in range(2**N)]
            for ex in det["executables"]
        ],
        dtype=float,
    )
    assert np.allclose((counts / shots) @ ZSIGN, zd, atol=1e-6), (
        "counts do not reproduce the record's <Z>"
    )
    n_distinct = len({tuple(np.round(r, 6)) for r in zi})
    out: dict = {
        "backend": rec["backend"],
        "timestamp_utc": rec["timestamp_utc"],
        "shots": shots,
        "n_inputs": len(zd),
        "n_distinct_inputs": n_distinct,
    }

    # ---- 1. linear-map descriptions
    out["linear_map"] = {}
    for name, (fit, params) in fits(zd, zi).items():
        c = chi2(zd, fit, shots)
        n_par = {"one factor": 1 / N, "factor per qubit": 1, "factor and offset per qubit": 2}[name]
        sim = sample_z(np.clip(fit, -1, 1), shots, B)
        c_sim = chi2(sim, fits(sim, zi)[name][0], shots)
        out["linear_map"][name] = {
            **{k: np.round(v, 4).tolist() for k, v in params.items()},
            "chi2_per_dof_by_qubit": np.round(c / (len(zd) - n_par), 2).tolist(),
            "chi2_total": float(c.sum()),
            "dof_total": float(N * len(zd) - N * n_par),
            "p_total": float((1 + (c_sim.sum(axis=-1) >= c.sum()).sum()) / (B + 1)),
            "p_by_qubit": np.round((1 + (c_sim >= c).sum(axis=0)) / (B + 1), 4).tolist(),
        }

    # ---- 2. batch normalisation
    diff = float(np.sqrt(((standardise(zd) - standardise(zi)) ** 2).mean()))
    affine = fits(zd, zi)["factor and offset per qubit"][0]
    sim = sample_z(np.clip(affine, -1, 1), shots, B)
    diff_sim = np.sqrt(((standardise(sim) - standardise(zi)) ** 2).mean(axis=(-1, -2)))
    raw = float(np.sqrt(((zd - zi) ** 2).mean()))
    out["batch_normalisation"] = {
        "rms_difference_raw": raw,
        "rms_difference_after_normalising": diff,
        "sampling_alone_after_normalising_mean": float(diff_sim.mean()),
        "sampling_alone_95pct": [
            float(np.percentile(diff_sim, 2.5)),
            float(np.percentile(diff_sim, 97.5)),
        ],
        "p": float((1 + (diff_sim >= diff).sum()) / (B + 1)),
        "note": "raw is in <Z> units; normalised values are in batch standard deviations",
    }

    # ---- 3. which inputs change class if noise only shrinks <Z>?
    lg_ref = np.array(rec["predictions"]["quantum_reference"]["logits"])
    lg_dev = np.array(rec["predictions"]["quantum"]["logits"])
    a = np.hstack([zi, np.ones((len(zi), 1))])
    coef, *_ = np.linalg.lstsq(a, lg_ref, rcond=None)  # logits = z @ W + b, recovered exactly
    assert np.abs(a @ coef - lg_ref).max() < 1e-4, "decoder is not linear in <Z>"
    assert np.abs(np.hstack([zd, np.ones((len(zd), 1))]) @ coef - lg_dev).max() < 1e-3, (
        "device logits do not follow"
    )
    dw, db = coef[:N, 1] - coef[:N, 0], float(coef[N, 1] - coef[N, 0])
    m_ref, m_dev = zi @ dw + db, zd @ dw + db  # margin > 0 means class 1
    f = out["linear_map"]["one factor"]["gamma"]
    m_shrunk = f * (zi @ dw) + db
    flips_obs = np.flatnonzero(np.sign(m_dev) != np.sign(m_ref))
    flips_pred = np.flatnonzero(np.sign(m_shrunk) != np.sign(m_ref))
    # the f at which each input's class would change (only inputs the bias pulls the other way have one)
    lin = zi @ dw
    f_crit = np.where(np.sign(lin) != np.sign(db), -db / np.where(lin == 0, np.nan, lin), 0.0)
    f_crit = np.where((f_crit > 0) & (f_crit < 1), f_crit, 0.0)
    # sampling error of each device margin, from that circuit's own counts
    m_shot = ZSIGN @ dw + db
    p = counts / shots
    m_sd = np.sqrt(((p * m_shot**2).sum(axis=1) - (p @ m_shot) ** 2) / shots)
    resid = (m_dev - m_shrunk) / np.clip(m_sd, 1e-9, None)
    out["shrink_only_prediction"] = {
        "decoder_margin_weights": np.round(dw, 4).tolist(),
        "decoder_margin_bias": round(db, 4),
        "shrink_factor_used": f,
        "inputs_that_changed_class_on_device": flips_obs.tolist(),
        "inputs_predicted_to_change_at_that_shrink": flips_pred.tolist(),
        "exact_margin_of_changed_inputs": np.round(m_ref[flips_obs], 3).tolist(),
        "device_margin_of_changed_inputs": np.round(m_dev[flips_obs], 3).tolist(),
        "sampling_sd_of_those_margins": np.round(m_sd[flips_obs], 3).tolist(),
        "smallest_abs_exact_margin": float(np.abs(m_ref).min()),
        "largest_critical_shrink_over_inputs": float(f_crit.max()),
        "inputs_with_a_critical_shrink": int((f_crit > 0).sum()),
        "median_abs_margin": {
            "exact": float(np.median(np.abs(m_ref))),
            "device": float(np.median(np.abs(m_dev))),
            "shrink_only": float(np.median(np.abs(m_shrunk))),
        },
        "margin_residual_rms_in_sampling_units": float(np.sqrt((resid**2).mean())),
        "margin_residual_mean_in_sampling_units": float(resid.mean()),
        "accuracy_if_shrunk_to": {
            str(x): float((np.sign(x * lin + db) == np.sign(m_ref)).mean())
            for x in (0.8, 0.6, 0.4, 0.3, 0.2, 0.1, 0.05)
        },
    }
    return out


def main() -> None:
    results = []
    for pattern in (
        "results/phase3/cepheus_forward/*18-41-40*parity.json",
        "results/phase3/garnet_forward/*06-08-10*parity.json",
    ):
        (path,) = glob.glob(str(REPO / pattern))
        r = analyse(Path(path))
        results.append(r)
        print(
            f"\n== {r['backend']} {r['timestamp_utc']}: {r['n_inputs']} inputs ({r['n_distinct_inputs']} distinct) x {r['shots']} shots"
        )
        for name, v in r["linear_map"].items():
            print(
                f"  {name:<28} gamma {v['gamma']}" + (f" beta {v['beta']}" if "beta" in v else "")
            )
            print(
                f"  {'':<28} chi2/dof by qubit {v['chi2_per_dof_by_qubit']}, total {v['chi2_total']:.0f} on {v['dof_total']:.0f}, "
                f"p={v['p_total']:.4f}, p by qubit {v['p_by_qubit']}"
            )
        b = r["batch_normalisation"]
        print(
            f"  batch normalisation: raw RMS difference {b['rms_difference_raw']:.3f}; after normalising {b['rms_difference_after_normalising']:.3f} "
            f"(sampling alone {b['sampling_alone_after_normalising_mean']:.3f}, 95% {np.round(b['sampling_alone_95pct'], 3).tolist()}), p={b['p']:.4f}"
        )
        s = r["shrink_only_prediction"]
        for k, v in s.items():
            print(f"  {k}: {v}")
    OUT.write_text(json.dumps({"replicates": B, "devices": results}, indent=1), encoding="utf-8")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
