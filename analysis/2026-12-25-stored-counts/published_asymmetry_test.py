"""Garnet only: does the published readout asymmetry improve held-out predictions with no fitted readout number?

Three one-number models (only the gate-error factor is fitted, on half the circuits, scored on the other half):
  symmetric    the repository's model: one flip probability per qubit, from the published readout fidelity
  asymmetric   published readout_error_0_to_1 and readout_error_1_to_0 used as they are
  swapped      the same two numbers the other way round (a check that the direction matters)

Usage: python published_asymmetry_test.py <repo root> <output json>
"""

import glob
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

REPO, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
import coherent_fit as cf  # noqa: E402


def run(label, det, folds):
    idx = list(range(len(det["executables"])))
    t = cf.Template(det, idx)
    counts = np.array(
        [
            [det["executables"][i]["counts"].get(format(k, "04b"), 0) for k in range(cf.DIM)]
            for i in idx
        ],
        float,
    )
    wires = {int(w): str(q) for w, q in det["physical_qubit_of_wire"].items()}
    e01 = np.array(
        [det["calibration"]["qubits"][wires[w]]["readout_error_0_to_1"] for w in range(cf.N)]
    )
    e10 = np.array(
        [det["calibration"]["qubits"][wires[w]]["readout_error_1_to_0"] for w in range(cf.N)]
    )
    sym = np.array([t.noise["readout_bitflip"][w] for w in range(cf.N)])
    readouts = {
        "symmetric (repository)": cf.readout_matrix(sym, np.zeros((4, 4))),
        "asymmetric as published": cf.readout_matrix(e01, np.diag(e10 - e01)),
        "asymmetric swapped": cf.readout_matrix(e10, np.diag(e01 - e10)),
    }
    assert np.abs(readouts["symmetric (repository)"] - t.readout).max() < 1e-12
    res = {
        "label": label,
        "published_0_to_1_pct": (100 * e01).round(2).tolist(),
        "published_1_to_0_pct": (100 * e10).round(2).tolist(),
        "repository_symmetric_pct": (100 * sym).round(2).tolist(),
        "models": {},
    }
    for name, R in readouts.items():
        cache = {}

        def ll(s, rows):
            key = (round(float(s), 6), len(rows), int(rows[0]))
            if key not in cache:
                cache[key] = t.probabilities(scale=float(s), rows=rows, raw=True)
            return float((counts[rows] * np.log(np.clip(cache[key] @ R.T, cf.wn.EPS, None))).sum())

        held, factors = 0.0, []
        for k in (0, 1):
            train, test = np.flatnonzero(folds != k), np.flatnonzero(folds == k)
            r = minimize_scalar(
                lambda s: -ll(s, train),
                bounds=(0.05, 8.0),
                method="bounded",
                options={"xatol": 1e-4},
            )
            held += ll(r.x, test)
            factors.append(round(float(r.x), 3))
        res["models"][name] = {"held_out_loglik": held, "factor_by_half": factors}
    base = res["models"]["symmetric (repository)"]["held_out_loglik"]
    for name, m in res["models"].items():
        m["held_out_minus_symmetric"] = m["held_out_loglik"] - base
        print(
            f"   {label:<34} {name:<26} held-out {m['held_out_loglik']:10.1f} ({m['held_out_minus_symmetric']:+6.1f})  factor by half {m['factor_by_half']}"
        )
    return res


out = []
g = json.loads(
    Path(
        sorted(glob.glob(str(REPO / "results/phase4/gradient/*garnet*.gradient.tasks.json")))[0]
    ).read_text(encoding="utf-8")
)
det = dict(g["tasks"][1])
det["calibration"] = g["calibration"]
out.append(
    run(
        "Garnet gradient, 56 circuits",
        det,
        np.array([(i // 2) % 2 for i in range(len(det["executables"]))]),
    )
)
(f,) = glob.glob(str(REPO / "results/phase3/garnet_forward/*06-08-10*.task_details.json"))
d = json.loads(Path(f).read_text(encoding="utf-8"))
keys = [json.dumps(e["inputs"], sort_keys=True) for e in d["executables"]]
order = {k: n for n, k in enumerate(sorted(set(keys)))}
out.append(run("Garnet forward, 52 circuits", d, np.array([order[k] % 2 for k in keys])))
print(
    "   published 0->1 %",
    out[0]["published_0_to_1_pct"],
    "1->0 %",
    out[0]["published_1_to_0_pct"],
    "repository symmetric %",
    out[0]["repository_symmetric_pct"],
)
OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
