"""Check on coherent_fit.py: are its held-out scores for the coherent models an optimiser artefact?

coherent_fit.py starts each half's fit from "no coherent error". The two halves of the Cepheus
gradient task then returned cz phases of equal size and opposite sign, which could mean the
likelihood has two optima and each half fell into a different one. Here every half is fitted
from many random starting points; the optimum that fits the training half best is the one whose
held-out score counts.

Usage:  python coherent_multistart.py <repo root> <output json> <device text> <model name> [starts]
"""

from __future__ import annotations

import glob
import json
import sys
import time
from pathlib import Path

import numpy as np

REPO, OUT, DEVICE, MODEL = (
    Path(sys.argv[1]).resolve(),
    Path(sys.argv[2]).resolve(),
    sys.argv[3],
    sys.argv[4],
)
STARTS = int(sys.argv[5]) if len(sys.argv) > 5 else 8
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = [sys.argv[0], str(REPO), str(OUT)]
import coherent_fit as cf  # noqa: E402

rng = np.random.default_rng(20261229)


def main() -> None:
    (f,) = [
        g
        for g in sorted(glob.glob(str(REPO / "results/phase4/gradient/*.gradient.tasks.json")))
        if DEVICE in g
    ]
    d = json.loads(Path(f).read_text(encoding="utf-8"))
    det = dict(d["tasks"][1])
    det["calibration"] = d["calibration"]
    idx = list(range(len(det["executables"])))
    folds = np.array([(i // 2) % 2 for i in idx])
    t = cf.Template(det, idx)
    counts = np.array(
        [
            [det["executables"][i]["counts"].get(format(k, "04b"), 0) for k in range(cf.DIM)]
            for i in idx
        ],
        dtype=float,
    )
    blocks = cf.MODELS[MODEL]
    free = np.concatenate([[blocks[0]], np.repeat(blocks[1:], 4)])
    x0 = np.concatenate([[1.0], np.zeros(12)])
    out = {"device": d["backend"], "model": MODEL, "starts": STARTS + 1, "folds": []}
    t0 = time.time()
    for k in (0, 1):
        train, test = np.flatnonzero(folds != k), np.flatnonzero(folds == k)
        x_scale = cf.fit(t, counts, train, cf.MODELS["scale"], x0)
        base_train, base_test = (
            -cf.nll(x_scale, t, counts, train),
            -cf.nll(x_scale, t, counts, test),
        )
        runs = []
        for s in range(STARTS + 1):
            start = x_scale.copy()
            if s > 0:  # start 0 is "no coherent error", as in coherent_fit.py
                start[1:9] = rng.uniform(-0.45, 0.45, 8)
                start[9:13] = rng.uniform(-0.10, 0.10, 4)
                start[~free] = x_scale[~free]
            x = cf.fit(t, counts, train, blocks, start)
            runs.append(
                {
                    "train_gain": -cf.nll(x, t, counts, train) - base_train,
                    "test_gain": -cf.nll(x, t, counts, test) - base_test,
                    "x": x.tolist(),
                }
            )
            r = runs[-1]
            print(
                f"   fold {k} start {s}: train {r['train_gain']:+7.1f}  held-out {r['test_gain']:+7.1f} | factor {x[0]:.2f}"
                f" cz {np.degrees(x[1:5]).round(0).tolist()} local {np.degrees(x[5:9]).round(0).tolist()}"
                f" over-rot % {(100 * x[9:13]).round(1).tolist()}  ({time.time() - t0:.0f} s)",
                flush=True,
            )
        best = max(runs, key=lambda r: r["train_gain"])
        out["folds"].append(
            {
                "fold": k,
                "runs": runs,
                "best_train_gain": best["train_gain"],
                "held_out_gain_of_best": best["test_gain"],
            }
        )
        OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    total = sum(f_["held_out_gain_of_best"] for f_ in out["folds"])
    out["held_out_minus_scale"] = total
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(
        f"== {d['backend']} | {MODEL}: held-out gain over the one-factor model, best-of-{STARTS + 1} starts per half: {total:+.1f}"
        f" (per half {[round(f_['held_out_gain_of_best'], 1) for f_ in out['folds']]}; training gain"
        f" {[round(f_['best_train_gain'], 1) for f_ in out['folds']]})"
    )


if __name__ == "__main__":
    main()
