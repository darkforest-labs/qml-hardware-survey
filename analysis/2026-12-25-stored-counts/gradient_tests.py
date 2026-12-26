"""Free, offline tests on the two stored hardware gradients. numpy only.

Everything is rebuilt from the raw counts in `results/phase4/gradient`. Three
questions, each taken from a published paper (docs/reanalysis-2026-12-25.md,
section F, names them):

1. Rescale or rotate? Fit the device's Jacobian as one number times the exact
   Jacobian and ask whether what is left over is more than sampling leaves.
   Also the kept fraction by position in the circuit (encoding angles, first
   layer, second layer).
2. Are small gradient entries less reliable on hardware than sampling alone
   makes them? (The premise of gradient pruning.)
3. How much of the device's error is sampling and how much is device noise,
   and at what shot count are the two equal?

Reference distributions come from simulating the same 57 circuits and drawing
counts at the same shot number:

  ideal   exact circuit, sampling only
  wn      exact distribution mixed with uniform, then readout flips (a pure rescale)
  loc     the repository's calibration noise model with its gate errors
          multiplied by the factor fitted to that device's FORWARD pass

This script loads neither torch nor PennyLane nor the Braket SDK, so it runs in
little memory. The loss gradient is rebuilt by the
chain rule from quantities the record stores; the script checks that this
reproduces the record's own exact and device gradients before it uses it.

No AWS access, no paid call. Usage:

    python gradient_tests.py <repo root> <white_noise_test.json> <output json>
"""

from __future__ import annotations

import glob
import json
import math
import os
import sys
from pathlib import Path

# The matrices here are 16 x 16, so extra BLAS threads only add overhead. Set before numpy loads.
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import numpy as np  # noqa: E402

REPO = Path(sys.argv[1]).resolve()
WN_JSON = Path(sys.argv[2]).resolve()
OUT = Path(sys.argv[3]).resolve()
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fastsim  # noqa: E402
import white_noise_test as wn  # noqa: E402  (numpy only; for its calibration and readout helpers)

N, DIM = 4, 16
Z1 = wn.SIGN[:N]  # the four weight-1 strings: [4, 16]
RNG = np.random.default_rng(20261226)
B = 2000
GROUPS = {
    "encoding angles": slice(0, 4),
    "first layer": slice(4, 16),
    "second layer": slice(16, 28),
}
PARAM_ORDER = (
    "quantum_weights",
    "encoder.weight",
    "encoder.bias",
    "decoder.weight",
    "decoder.bias",
)


def z_and_jacobian(counts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """counts [..., 57, 16] -> forward <Z> [..., 4] and Jacobian [..., 4, 28].

    Circuit 0 is the forward circuit; circuits 1+2k and 2+2k have angle k shifted
    up and down by pi/2. One Jacobian column is half their difference.
    """
    z = (counts / counts.sum(axis=-1, keepdims=True)) @ Z1.T  # [..., 57, 4]
    up, down = z[..., 1::2, :], z[..., 2::2, :]
    return z[..., 0, :], np.swapaxes((up - down) / 2.0, -1, -2)


def draw(probs: np.ndarray, shots: int, reps: int) -> np.ndarray:
    p = np.clip(probs, 0, None)
    p = p / p.sum(axis=-1, keepdims=True)
    return np.stack([RNG.multinomial(shots, q, size=reps) for q in p], axis=1).astype(float)


def rescale_stats(j: np.ndarray, jx: np.ndarray) -> dict[str, np.ndarray]:
    """Best single factor s with j ~ s * jx, what is left over, and the cosine."""
    dot = (j * jx).sum(axis=(-1, -2))
    s = dot / (jx * jx).sum()
    resid = ((j - np.asarray(s)[..., None, None] * jx) ** 2).sum(axis=(-1, -2))
    out = {
        "s": s,
        "resid_sq": resid,
        "cosine": dot / np.sqrt((j * j).sum(axis=(-1, -2)) * (jx * jx).sum()),
    }
    for name, sl in GROUPS.items():
        out[f"s[{name}]"] = (j[..., sl] * jx[..., sl]).sum(axis=(-1, -2)) / (jx[..., sl] ** 2).sum()
    return out


def sign_stats(j: np.ndarray, jx: np.ndarray) -> dict[str, np.ndarray]:
    """Share of entries with the exact sign: split by exact size, and by measured size.

    Entries whose exact value is zero have no sign to get right and are left out
    (in this circuit many derivatives vanish identically at the initial weights).
    """
    keep = np.abs(jx.reshape(-1)) > 1e-9
    flat, fx = j.reshape(*j.shape[:-2], -1)[..., keep], jx.reshape(-1)[keep]
    right = np.sign(flat) == np.sign(fx)
    small_exact = np.abs(fx) < np.median(np.abs(fx))
    small_meas = np.abs(flat) < np.median(np.abs(flat), axis=-1, keepdims=True)

    def share(mask: np.ndarray) -> np.ndarray:
        mask = np.broadcast_to(mask, right.shape)
        return (right & mask).sum(axis=-1) / mask.sum(axis=-1)

    rel = np.abs(flat - fx) / np.abs(fx)
    return {
        "entries with a nonzero exact value": np.broadcast_to(float(keep.sum()), right.shape[:-1]),
        "sign_ok, exact-small half": share(small_exact),
        "sign_ok, exact-large half": share(~small_exact),
        "sign_ok, measured-small half": share(small_meas),
        "sign_ok, measured-large half": share(~small_meas),
        "median relative error, exact-small half": np.median(rel[..., small_exact], axis=-1),
        "median relative error, exact-large half": np.median(rel[..., ~small_exact], axis=-1),
    }


def summarise(device: float, null: np.ndarray) -> dict[str, float]:
    lo, hi = np.percentile(null, [2.5, 97.5])
    p = 2 * min((1 + (null >= device).sum()), (1 + (null <= device).sum())) / (len(null) + 1)
    return {
        "device": float(device),
        "ref_mean": float(null.mean()),
        "ref_lo": float(lo),
        "ref_hi": float(hi),
        "p": float(min(p, 1.0)),
    }


class LossGradient:
    """The loss gradient over all 54 parameters as a function of (z, Jacobian).

    The model is x -> theta_enc = pi * tanh(W_enc x + b_enc); circuit(theta_enc, weights) -> z;
    logits = W_dec z + b_dec; cross-entropy with the label. With two classes the loss depends
    on the decoder only through dw = W_dec[0] - W_dec[1] and db = b_dec[0] - b_dec[1], which
    are recovered here from the record's exact gradient and exact outputs.
    """

    def __init__(self, record: dict, theta: np.ndarray, z_exact: np.ndarray, j_exact: np.ndarray):
        g = record["analytic"]["gradient"]
        self.y0 = 1.0 if record["label"] == 0 else 0.0
        self.x = np.asarray(record["input"], dtype=float)
        a = float(g["decoder.bias"][0])  # p0 - [label is 0]
        # v = a * dw
        v, *_ = np.linalg.lstsq(j_exact[:, N:].T, np.asarray(g["quantum_weights"]), rcond=None)
        self.dw = v / a
        p0 = a + self.y0
        self.db = math.log(p0 / (1 - p0)) - float(self.dw @ z_exact)
        # d theta_enc / d (W_enc x + b_enc)
        self.enc_slope = math.pi * (1 - (theta[:N] / math.pi) ** 2)

    def __call__(self, z: np.ndarray, j: np.ndarray) -> np.ndarray:
        """z [..., 4], j [..., 4, 28] -> gradient [..., 54] in the record's parameter order."""
        a = 1 / (1 + np.exp(-(z @ self.dw + self.db))) - self.y0  # [...]
        dtheta = a[..., None] * np.einsum("...qk,q->...k", j, self.dw)  # [..., 28]
        enc_b = dtheta[..., :N] * self.enc_slope
        enc_w = (enc_b[..., :, None] * self.x).reshape(*enc_b.shape[:-1], -1)
        dec_w = np.concatenate([a[..., None] * z, -a[..., None] * z], axis=-1)
        dec_b = np.stack([a, -a], axis=-1)
        return np.concatenate([dtheta[..., N:], enc_w, enc_b, dec_w, dec_b], axis=-1)

    def loss(self, z: np.ndarray) -> float:
        p0 = 1 / (1 + math.exp(-(float(z @ self.dw) + self.db)))
        return -math.log(p0 if self.y0 else 1 - p0)


def cosine(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (a * b).sum(axis=-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1))


def analyse(record_path: Path, wn_groups: list[dict]) -> dict:
    record = json.loads(record_path.read_text(encoding="utf-8"))
    tasks = json.loads(
        record_path.with_name(record_path.stem + ".tasks.json").read_text(encoding="utf-8")
    )
    backend, shots = record["backend"], record["shots"]

    # The 57 circuits in the order: forward, then (up, down) per angle.
    dets = []
    for t in tasks["tasks"]:
        det = dict(t)
        det["calibration"] = tasks["calibration"]
        dets += [(det, i) for i in range(len(det["executables"]))]
    fwd_inputs = dets[0][0]["executables"][0]["inputs"]
    theta = np.array(
        [fwd_inputs[k] for k in sorted(fwd_inputs, key=lambda k: int(k.split("_")[1]))]
    )
    for k in range(len(theta)):  # the shifted circuits are where this script assumes them to be
        for pos, sign in ((1 + 2 * k, 1.0), (2 + 2 * k, -1.0)):
            d, i = dets[pos]
            assert (
                abs(d["executables"][i]["inputs"][f"p_{k}"] - (theta[k] + sign * math.pi / 2))
                < 1e-5
            )
    counts = np.array(
        [
            [d["executables"][i]["counts"].get(format(k, "04b"), 0) for k in range(DIM)]
            for d, i in dets
        ],
        dtype=float,
    )
    z_dev, j_dev = z_and_jacobian(counts)

    # Factors fitted elsewhere: gate-error factor from this device's 52-circuit forward pass,
    # white-noise f from this gradient group itself (the best pure rescale of this data).
    fwd = next(g for g in wn_groups if g["backend"] == backend and "forward 52x" in g["label"])
    grad = next(g for g in wn_groups if g["backend"] == backend and "gradient" in g["label"])
    factor, f_wn = fwd["fits"]["loc"]["factor"], grad["fits"]["wn_ro"]["f"]

    p_ideal, p_loc, p_loc1, p_wn = [], [], [], []
    for det, i in dets:
        base = wn.cal_noise(det)
        pi = fastsim.program_from_qasm(det, i, compiled=False).probabilities()
        pc = fastsim.program_from_qasm(det, i, compiled=True).probabilities()
        assert np.abs(pi - pc).max() < 1e-9, "compiled program differs from the submitted one"
        noisy = fastsim.program_from_qasm(det, i, compiled=True, noise=base)
        p_ideal.append(pi)
        p_loc.append(noisy.probabilities(factor))
        p_loc1.append(noisy.probabilities(1.0))
        p_wn.append(wn.readout_matrix(base) @ (f_wn * pi + (1 - f_wn) / DIM))
    refs = {"ideal": np.array(p_ideal), "wn": np.array(p_wn), "loc": np.array(p_loc)}
    z_exact, j_exact = z_and_jacobian(refs["ideal"] * shots)

    # Checks that tie this numpy-only path to numbers computed elsewhere.
    checks = {
        "exact <Z> vs the record (PennyLane)": float(
            np.abs(z_exact - np.asarray(record["analytic"]["expvals"])).max()
        ),
        "published-calibration log-likelihood vs white_noise_test.json (Braket circuit path)": float(
            abs(
                wn.loglik(counts, np.clip(np.array(p_loc1), wn.EPS, None)).sum()
                - grad["fits"]["loc1"]["loglik"]
            )
        ),
    }
    lg = LossGradient(record, theta, z_exact, j_exact)
    flat = lambda d: np.concatenate([np.asarray(d[k], dtype=float) for k in PARAM_ORDER])  # noqa: E731
    g_exact, g_dev = lg(z_exact, j_exact), lg(z_dev, j_dev)
    checks["exact loss gradient rebuilt vs the record"] = float(
        np.abs(g_exact - flat(record["analytic"]["gradient"])).max()
    )
    checks["device loss gradient rebuilt from counts vs the record"] = float(
        np.abs(g_dev - flat(record["device"]["gradient"])).max()
    )
    checks["exact loss vs the record"] = abs(lg.loss(z_exact) - record["analytic"]["loss"])
    checks["device loss vs the record"] = abs(lg.loss(z_dev) - record["device"]["loss"])
    assert checks["exact <Z> vs the record (PennyLane)"] < 1e-5, checks
    assert (
        checks[
            "published-calibration log-likelihood vs white_noise_test.json (Braket circuit path)"
        ]
        < 0.05
    ), checks
    assert (
        max(
            checks["exact loss gradient rebuilt vs the record"],
            checks["device loss gradient rebuilt from counts vs the record"],
        )
        < 2e-5
    ), checks

    out: dict = {
        "backend": backend,
        "shots": shots,
        "forward_fitted_gate_error_factor": factor,
        "white_noise_f_of_this_group": f_wn,
        "checks": checks,
        "tests": {},
    }

    # ---- 1 and 2: Jacobian (4 outputs x 28 angles = 112 entries)
    dev_r, dev_s = rescale_stats(j_dev, j_exact), sign_stats(j_dev, j_exact)
    for name, probs in refs.items():
        _, j_sim = z_and_jacobian(draw(probs, shots, B))
        r, s = rescale_stats(j_sim, j_exact), sign_stats(j_sim, j_exact)
        out["tests"][name] = {
            "rescale": {k: summarise(float(dev_r[k]), r[k]) for k in dev_r},
            "signs": {k: summarise(float(dev_s[k]), s[k]) for k in dev_s},
            "expected_s_by_group": {
                g: float(rescale_stats(z_and_jacobian(probs * shots)[1], j_exact)[f"s[{g}]"])
                for g in GROUPS
            },
        }

    # ---- 3: sampling against device noise, for the Jacobian and for the loss gradient
    circuit_w = np.arange(54) < 24
    zb, jb = z_and_jacobian(draw(counts / shots, shots, B))
    gb = lg(zb, jb)

    def split(err_sq: float, var: np.ndarray) -> dict[str, float]:
        v = float(var.mean())
        device = err_sq - v
        return {
            "error_sq_at_this_shot_count": err_sq,
            "sampling_part": v,
            "device_part": device,
            "device_share_of_error_sq": device / err_sq,
            "shots_where_sampling_equals_device": (shots * v / device)
            if device > 0
            else float("inf"),
        }

    out["error_split"] = {
        "jacobian (112 entries)": split(
            float(((j_dev - j_exact) ** 2).sum()), ((jb - j_dev) ** 2).sum(axis=(-1, -2))
        ),
        "loss gradient (54 entries)": split(
            float(((g_dev - g_exact) ** 2).sum()), ((gb - g_dev) ** 2).sum(axis=-1)
        ),
        "loss gradient, circuit weights (24)": split(
            float(((g_dev - g_exact)[circuit_w] ** 2).sum()),
            ((gb - g_dev)[:, circuit_w] ** 2).sum(axis=-1),
        ),
    }
    # The same split applied to 200 simulated devices that have sampling error only:
    # the device part should average zero, and its spread says how small a device part can be told from none.
    sims = draw(refs["ideal"], shots, 200)
    parts = []
    for c in sims:
        zs, js = z_and_jacobian(c)
        zbs, jbs = z_and_jacobian(draw(c / shots, shots, 300))
        gs, gbs = lg(zs, js), lg(zbs, jbs)
        parts.append(
            [
                ((js - j_exact) ** 2).sum() - ((jbs - js) ** 2).sum(axis=(-1, -2)).mean(),
                ((gs - g_exact) ** 2).sum() - ((gbs - gs) ** 2).sum(axis=-1).mean(),
                ((gs - g_exact)[circuit_w] ** 2).sum()
                - ((gbs - gs)[:, circuit_w] ** 2).sum(axis=-1).mean(),
            ]
        )
    parts = np.array(parts)
    for i, key in enumerate(out["error_split"]):
        out["error_split"][key]["device_part_if_sampling_only_mean"] = float(parts[:, i].mean())
        out["error_split"][key]["device_part_if_sampling_only_95pct"] = float(
            np.percentile(parts[:, i], 95)
        )

    # Mean cosine with the exact loss gradient at other shot counts, for the two simulated descriptions.
    curve = []
    for n in (1, 2, 5, 10, 20, 50, 100, 200, 1000, 5000):
        row = {"shots": n}
        for label, probs in (("loc", refs["loc"]), ("ideal", refs["ideal"])):
            g = lg(*z_and_jacobian(draw(probs, n, 500)))
            row[f"{label}_cos_all"] = float(np.nanmean(cosine(g, g_exact)))
            row[f"{label}_cos_circuit"] = float(
                np.nanmean(cosine(g[:, circuit_w], g_exact[circuit_w]))
            )
        curve.append(row)
    out["cosine_by_shots"] = curve
    out["cosine_device_at_200"] = {
        "all": float(cosine(g_dev, g_exact)),
        "circuit": float(cosine(g_dev[circuit_w], g_exact[circuit_w])),
    }
    out["cosine_without_sampling"] = {}
    for label, probs in (("loc", refs["loc"]), ("wn", refs["wn"])):
        g = lg(*z_and_jacobian(probs * shots))
        out["cosine_without_sampling"][label] = {
            "all": float(cosine(g, g_exact)),
            "circuit": float(cosine(g[circuit_w], g_exact[circuit_w])),
            "norm_ratio": float(np.linalg.norm(g) / np.linalg.norm(g_exact)),
        }
    return out


def main() -> None:
    wn_groups = json.loads(WN_JSON.read_text(encoding="utf-8"))["groups"]
    results = []
    for f in sorted(glob.glob(str(REPO / "results/phase4/gradient/*.gradient.json"))):
        r = analyse(Path(f), wn_groups)
        results.append(r)
        print(
            f"\n== {r['backend']}  ({r['shots']} shots; forward-fitted gate-error factor "
            f"{r['forward_fitted_gate_error_factor']}, white-noise f {r['white_noise_f_of_this_group']:.3f})"
        )
        print("  checks (largest differences):", {k: f"{v:.1e}" for k, v in r["checks"].items()})
        for ref in ("ideal", "wn", "loc"):
            t = r["tests"][ref]
            print(f"  reference '{ref}':")
            for k, v in t["rescale"].items():
                print(
                    f"    {k:<24} device {v['device']:.4f} | ref {v['ref_mean']:.4f} [{v['ref_lo']:.4f}, {v['ref_hi']:.4f}] p={v['p']:.3f}"
                )
            for k, v in t["signs"].items():
                print(
                    f"    {k:<42} device {v['device']:.3f} | ref {v['ref_mean']:.3f} [{v['ref_lo']:.3f}, {v['ref_hi']:.3f}] p={v['p']:.3f}"
                )
            print(
                "    kept fraction expected without sampling:",
                {g: round(v, 3) for g, v in t["expected_s_by_group"].items()},
            )
        for k, v in r["error_split"].items():
            print(
                f"  error split, {k}: total {v['error_sq_at_this_shot_count']:.5f} = sampling {v['sampling_part']:.5f}"
                f" + device {v['device_part']:.5f} ({100 * v['device_share_of_error_sq']:.0f}% device);"
                f" equal at {v['shots_where_sampling_equals_device']:.0f} shots;"
                f" a sampling-only device gives a device part of {v['device_part_if_sampling_only_mean']:.5f} on average,"
                f" below {v['device_part_if_sampling_only_95pct']:.5f} in 95% of cases"
            )
        print(f"  device cosine at 200 shots: {r['cosine_device_at_200']}")
        print("  mean cosine with the exact loss gradient by shots (all 54 | circuit weights 24):")
        for row in r["cosine_by_shots"]:
            print(
                f"    {row['shots']:>5} shots: noise model {row['loc_cos_all']:.3f} | {row['loc_cos_circuit']:.3f}"
                f"   exact circuit {row['ideal_cos_all']:.3f} | {row['ideal_cos_circuit']:.3f}"
            )
        print(
            "  without sampling:",
            {
                k: {a: round(b, 3) for a, b in v.items()}
                for k, v in r["cosine_without_sampling"].items()
            },
        )
    OUT.write_text(json.dumps({"replicates": B, "devices": results}, indent=1), encoding="utf-8")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
