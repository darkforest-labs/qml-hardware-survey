"""Free, offline test: does a coherent error account for what the calibration model misses?

The gradient tests found that Rigetti Cepheus turned the gradient as well as
shrinking it, which no depolarizing model can do. This script adds coherent
errors to the repository's calibration noise model and asks whether they
describe circuits they were not fitted to:

  scale        every gate-error probability times one factor          (1 number)
  cz phase     + a conditional-phase error on each of the 4 cz pairs  (5)
  local phase  + a z rotation on each wire after every cz on it       (5)
  over-rot     + a fractional over-rotation of each wire's pulses     (5)
  all          all of the above                                       (13)
  white        exact distribution mixed with uniform                  (1)

and, since the coherent terms turned out not to transfer, three readout models
on top of `scale`:

  readout levels      a fitted symmetric flip probability per wire    (5)
  asymmetric readout  + a different rate for reading a 1 than a 0     (9)
  readout crosstalk   + dependence on which other wires hold a 1      (21)

Each is fitted by maximum likelihood to half of a task's circuits and scored
on the other half (both ways round). For the two gradient tasks the held-out
predictions are then used to ask the question that matters: does the model
predict a Jacobian that is turned by as much as the device's was?

All circuits of one task share one compiled program, so they are simulated as
a batch (numpy only, exact density matrices). The batch simulator is checked
here against `fastsim` and, for the coherent terms, against a plain
one-circuit implementation.

No AWS access, no paid call. Usage:

    python coherent_fit.py <repo root> <output json> [text a group's label must contain]

With COHERENT_FIT_SKIP_COHERENT=1 in the environment the four coherent models
are skipped (used for the two forward tasks).
"""

from __future__ import annotations

import glob
import json
import math
import os
import re
import sys
import time
from pathlib import Path

# The matrices here are 16 x 16, so extra BLAS threads only add overhead. Set before numpy loads.
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import numpy as np  # noqa: E402
from scipy.optimize import minimize  # noqa: E402

REPO, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
# optional: run only the groups whose label contains this text
ONLY = sys.argv[3] if len(sys.argv) > 3 else ""
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = [sys.argv[0], str(REPO), str(OUT)]  # white_noise_test reads these at import
import analyse_task_details as atd  # noqa: E402  (numpy only at import)
import fastsim  # noqa: E402
import white_noise_test as wn  # noqa: E402

N, DIM = 4, 16
RNG = np.random.default_rng(20261228)
BIT = np.array([[(k >> (N - 1 - w)) & 1 for k in range(DIM)] for w in range(N)])  # [wire, outcome]
ZS = 1.0 - 2.0 * BIT  # +1 for bit 0, -1 for bit 1
SAME = [
    (BIT[w][:, None] == BIT[w][None, :]).astype(float) for w in range(N)
]  # row and column agree on wire w
FLIP = [np.arange(DIM) ^ (1 << (N - 1 - w)) for w in range(N)]
IDX = [2 * BIT[w][:, None] + BIT[w][None, :] for w in range(N)]  # index into a flattened 2x2 gate
OTHERS = []
for _w in range(N):
    _m = np.ones((DIM, DIM))
    for _v in range(N):
        if _v != _w:
            _m = _m * SAME[_v]
    OTHERS.append(_m)


P_TO, P_BACK = [], []  # axis orders that bring (row bit, column bit) of one wire to the front
for _w in range(N):
    _order = (
        [0, 1 + _w, 1 + N + _w]
        + [1 + v for v in range(N) if v != _w]
        + [1 + N + v for v in range(N) if v != _w]
    )
    P_TO.append(_order)
    P_BACK.append(list(np.argsort(_order)))


class Template:
    """One compiled program and the input sets of a batch of circuits that share it.

    The program is cut into segments at its cz gates. Inside a segment every operation acts on
    one qubit, so operations on different wires commute and are grouped by wire. On one wire the
    depolarizing channel after each pulse commutes with every single-qubit unitary, so a wire's
    part of a segment is exactly: the product of its unitaries, then one depolarizing channel
    whose strength is the per-pulse strength compounded over the pulses. `reference_single`
    below does none of this and is the check.
    """

    def __init__(self, details: dict, indices: list[int]):
        self.wire_of = {int(q): int(w) for w, q in details["physical_qubit_of_wire"].items()}
        inputs = [details["executables"][i]["inputs"] for i in indices]
        self.c = len(indices)

        def angles(expr: str) -> np.ndarray:
            if "p_" not in expr:
                return np.full(self.c, atd._angle(expr, {}))
            return np.array([atd._angle(expr, inp) for inp in inputs])

        self.segments: list[
            tuple[dict, tuple | None]
        ] = []  # ({wire: [ops]}, cz pair that ends the segment or None)
        self.pairs: list[tuple[int, int]] = []
        current: dict[int, list] = {}
        for line in details["compiled_program_openqasm"].splitlines():
            line = line.strip().rstrip(";")
            m = re.fullmatch(r"(rx|rz)\((.+)\) \$(\d+)", line)
            if m:
                current.setdefault(self.wire_of[int(m.group(3))], []).append(
                    (m.group(1), angles(m.group(2)))
                )
                continue
            m = re.fullmatch(r"prx\(([^,]+),\s*([^,]+)\) \$(\d+)", line)
            if m:
                current.setdefault(self.wire_of[int(m.group(3))], []).append(
                    ("prx", angles(m.group(1)), angles(m.group(2)))
                )
                continue
            m = re.fullmatch(r"cz \$(\d+),\s*\$(\d+)", line)
            if m:
                a, b = self.wire_of[int(m.group(1))], self.wire_of[int(m.group(2))]
                self.segments.append((current, (a, b)))
                current = {}
                if tuple(sorted((a, b))) not in self.pairs:
                    self.pairs.append(tuple(sorted((a, b))))
                continue
            m = re.fullmatch(r"\w+\[(\d+)\] = measure \$(\d+)", line)
            if m:
                assert self.wire_of[int(m.group(2))] == int(m.group(1)), line
                continue
            if "$" in line:
                raise ValueError(f"unsupported native instruction: {line!r}")
        self.segments.append((current, None))
        self.pairs.sort()
        self.noise = wn.cal_noise(details)
        self.readout = wn.readout_matrix(self.noise)

    def probabilities(
        self,
        scale: float | None = 1.0,
        cz_phase=None,
        local_phase=None,
        over_rot=None,
        rows: np.ndarray | None = None,
        raw: bool = False,
    ) -> np.ndarray:
        """Outcome probabilities [circuits, 16]. `scale=None` gives the exact circuit (no noise, no readout).

        cz_phase: one conditional-phase error (radians) per pair in `self.pairs`;
        local_phase: one z-rotation angle per wire, applied after every cz that touches the wire;
        over_rot: one fractional over-rotation per wire, applied to every rx or prx pulse on it.
        """
        sel = slice(None) if rows is None else rows
        c = self.c if rows is None else len(rows)
        noisy = scale is not None
        p1 = (
            {w: min(v * scale, 0.75) for w, v in self.noise["depolarizing_per_rx"].items()}
            if noisy
            else {}
        )
        p2 = (
            {
                k: min(v * scale, 0.9375)
                for k, v in self.noise["two_qubit_depolarizing_per_cz"].items()
            }
            if noisy
            else {}
        )
        dphi = dict(zip(self.pairs, cz_phase)) if cz_phase is not None else {}
        rho = np.zeros((c, DIM, DIM), dtype=complex)
        rho[:, 0, 0] = 1.0
        carry = [0.0] * N  # z rotation owed to a wire from the cz before this segment

        def left_rz(v: np.ndarray, theta) -> None:  # v <- rz(theta) v, in place
            ph = np.exp(-0.5j * np.asarray(theta))
            v[:, 0, :] *= np.reshape(ph, (-1, 1))
            v[:, 1, :] *= np.reshape(ph.conj(), (-1, 1))

        def left_rx(v: np.ndarray, theta: np.ndarray) -> np.ndarray:  # rx(theta) v
            cs, sn = np.cos(theta / 2)[:, None], (-1j * np.sin(theta / 2))[:, None]
            out = np.empty_like(v)
            out[:, 0, :] = cs * v[:, 0, :] + sn * v[:, 1, :]
            out[:, 1, :] = sn * v[:, 0, :] + cs * v[:, 1, :]
            return out

        for ops_by_wire, cz in self.segments:
            for w in range(N):
                ops = ops_by_wire.get(w, [])
                if not ops and carry[w] == 0.0:
                    continue
                v = np.zeros((c, 2, 2), dtype=complex)
                v[:, 0, 0] = 1.0
                v[:, 1, 1] = 1.0
                if carry[w] != 0.0:
                    left_rz(v, carry[w])
                    carry[w] = 0.0
                pulses = 0
                kappa = 1.0 + (over_rot[w] if over_rot is not None else 0.0)
                for op in ops:
                    if op[0] == "rz":
                        left_rz(v, op[1][sel])
                    elif op[0] == "rx":
                        v = left_rx(v, op[1][sel] * kappa)
                        pulses += 1
                    else:  # prx(theta, phi) = rz(phi) rx(theta) rz(-phi)
                        left_rz(v, -op[2][sel])
                        v = left_rx(v, op[1][sel] * kappa)
                        left_rz(v, op[2][sel])
                        pulses += 1
                t = (
                    rho.reshape((c,) + (2,) * (2 * N))
                    .transpose(P_TO[w])
                    .reshape(c, 4, DIM * DIM // 4)
                )
                k = (v[:, :, None, :, None] * v.conj()[:, None, :, None, :]).reshape(c, 4, 4)
                t = k @ t
                if noisy and pulses:
                    lam = (1 - 4 * p1[w] / 3) ** pulses
                    mixed = (0.5 * (1 - lam)) * (t[:, 0, :] + t[:, 3, :])
                    t = lam * t
                    t[:, 0, :] += mixed
                    t[:, 3, :] += mixed
                rho = (
                    t.reshape((c, 2, 2) + (2,) * (2 * N - 2))
                    .transpose(P_BACK[w])
                    .reshape(c, DIM, DIM)
                )
            if cz is None:
                continue
            a, b = cz
            d = np.where(
                BIT[a] * BIT[b] == 1, -np.exp(1j * dphi.get(tuple(sorted((a, b))), 0.0)), 1.0
            )
            rho = rho * (d[:, None] * d.conj()[None, :])
            if noisy:
                p = p2[frozenset((a, b))]
                dd = rho * (SAME[a] * SAME[b])
                fab = FLIP[a][FLIP[b]]
                s = (
                    dd
                    + dd[:, FLIP[a][:, None], FLIP[a][None, :]]
                    + dd[:, FLIP[b][:, None], FLIP[b][None, :]]
                    + dd[:, fab[:, None], fab[None, :]]
                )
                rho = (1 - 16 * p / 15) * rho + (4 * p / 15) * s
            if local_phase is not None:
                carry[a] += float(local_phase[a])
                carry[b] += float(local_phase[b])
        probs = np.clip(np.real(np.einsum("cii->ci", rho)), 0.0, None)
        # raw: before the readout flips
        return probs @ self.readout.T if (noisy and not raw) else probs


def reference_single(
    t: Template, details: dict, index: int, scale: float, cz_phase, local_phase, over_rot
) -> np.ndarray:
    """The same model for one circuit, written the slow, obvious way (full matrices, Pauli sums)."""
    inputs = details["executables"][index]["inputs"]
    wire_of, noise = t.wire_of, t.noise
    dphi = dict(zip(t.pairs, cz_phase))
    rho = np.zeros((DIM, DIM), dtype=complex)
    rho[0, 0] = 1.0

    def apply(u: np.ndarray, targets: list[int]) -> None:
        nonlocal rho
        full = fastsim.embed(u, targets, N)
        rho = full @ rho @ full.conj().T

    def depolarize(targets: tuple[int, ...], p: float) -> None:
        nonlocal rho
        k = len(targets)
        idxs = [i for i in np.ndindex(*([4] * k)) if any(i)]
        acc = np.zeros_like(rho)
        for i in idxs:
            m = fastsim._pauli_full(targets, tuple(i), N)
            acc += m @ rho @ m
        rho = (1 - p) * rho + (p / len(idxs)) * acc

    for line in details["compiled_program_openqasm"].splitlines():
        line = line.strip().rstrip(";")
        m = re.fullmatch(r"(rx|rz)\((.+)\) \$(\d+)", line)
        if m:
            w, th = wire_of[int(m.group(3))], atd._angle(m.group(2), inputs)
            if m.group(1) == "rz":
                apply(fastsim._rz(th), [w])
            else:
                apply(fastsim._rx(th * (1 + over_rot[w])), [w])
                depolarize((w,), min(noise["depolarizing_per_rx"][w] * scale, 0.75))
            continue
        m = re.fullmatch(r"prx\(([^,]+),\s*([^,]+)\) \$(\d+)", line)
        if m:
            w = wire_of[int(m.group(3))]
            th, ph = atd._angle(m.group(1), inputs), atd._angle(m.group(2), inputs)
            apply(fastsim._rz(ph) @ fastsim._rx(th * (1 + over_rot[w])) @ fastsim._rz(-ph), [w])
            depolarize((w,), min(noise["depolarizing_per_rx"][w] * scale, 0.75))
            continue
        m = re.fullmatch(r"cz \$(\d+),\s*\$(\d+)", line)
        if m:
            a, b = wire_of[int(m.group(1))], wire_of[int(m.group(2))]
            apply(
                np.diag([1, 1, 1, -np.exp(1j * dphi[tuple(sorted((a, b)))])]).astype(complex),
                [a, b],
            )
            depolarize(
                (a, b),
                min(noise["two_qubit_depolarizing_per_cz"][frozenset((a, b))] * scale, 0.9375),
            )
            apply(fastsim._rz(local_phase[a]), [a])
            apply(fastsim._rz(local_phase[b]), [b])
    return t.readout @ np.clip(np.real(np.diag(rho)), 0, None)


# ---------------------------------------------------------------------------
MODELS = {  # name -> which blocks of the 13-vector are free: (scale, cz phase x4, local phase x4, over-rotation x4)
    "scale": (True, False, False, False),
    "scale + cz phase": (True, True, False, False),
    "scale + local phase": (True, False, True, False),
    "scale + over-rotation": (True, False, False, True),
    "scale + all coherent": (True, True, True, True),
}


def unpack(x: np.ndarray) -> dict:
    return {"scale": float(x[0]), "cz_phase": x[1:5], "local_phase": x[5:9], "over_rot": x[9:13]}


def nll(x: np.ndarray, t: Template, counts: np.ndarray, rows: np.ndarray) -> float:
    p = t.probabilities(rows=rows, **unpack(x))
    return -float((counts[rows] * np.log(np.clip(p, wn.EPS, None))).sum())


def fit(
    t: Template,
    counts: np.ndarray,
    rows: np.ndarray,
    blocks: tuple[bool, ...],
    start: np.ndarray,
    n_starts: int = 1,
) -> np.ndarray:
    free = np.concatenate([[blocks[0]], np.repeat(blocks[1:], 4)])
    lo = np.concatenate(
        [[0.05], np.full(4, -math.pi / 2), np.full(4, -math.pi / 2), np.full(4, -0.25)]
    )
    hi = np.concatenate([[8.0], np.full(4, math.pi / 2), np.full(4, math.pi / 2), np.full(4, 0.25)])

    def objective(z: np.ndarray) -> float:
        x = start.copy()
        x[free] = z
        return nll(x, t, counts, rows)

    best = None
    starts = [start[free]]
    if free.sum() > 1:  # further starts, nudged, to notice a bad local optimum
        for _ in range(n_starts - 1):
            z = start[free] + RNG.normal(0, 0.05, free.sum())
            starts.append(np.clip(z, lo[free], hi[free]))
    for z0 in starts:
        r = minimize(
            objective,
            z0,
            method="L-BFGS-B",
            bounds=list(zip(lo[free], hi[free])),
            options={"maxiter": 120, "ftol": 1e-9},
        )
        if best is None or r.fun < best.fun:
            best = r
    x = start.copy()
    x[free] = best.x
    return x


def readout_matrix(e: np.ndarray, cross: np.ndarray) -> np.ndarray:
    """Confusion matrix R[read, true] for flips that are independent given the true state.

    Wire w is misread with probability e[w] + sum over other wires v of cross[w, v] * (true bit of v):
    `cross` lets a wire's readout error depend on what its neighbours hold. cross = 0 is the
    repository's independent symmetric bit flip.
    """
    q = np.clip(e[None, :] + BIT.T @ cross.T, 1e-6, 0.5)  # [true state, wire]
    differs = BIT.T[:, None, :] != BIT.T[None, :, :]  # [read, true, wire]
    return np.where(differs, q[None, :, :], 1 - q[None, :, :]).prod(axis=-1)


def fit_readout(
    t: Template, counts: np.ndarray, rows: np.ndarray, scale0: float, kind: str
) -> np.ndarray:
    """Gate-error factor plus fitted readout. Returns the 21-vector (factor, 4 levels, 4x4 state dependence).

    kind "levels": one symmetric flip probability per wire (5 numbers in all);
    kind "asymmetric": plus each wire's own-state term, so reading a 1 can fail more often than reading a 0 (9);
    kind "crosstalk": plus the 12 terms by which a wire's flip probability depends on its neighbours' states (21).
    """
    e0 = np.array([t.noise["readout_bitflip"][w] for w in range(N)])
    x0 = np.concatenate([[scale0], e0, np.zeros(16)])
    own = np.eye(N, dtype=bool).reshape(-1)
    free = np.concatenate(
        [
            np.ones(5, bool),
            {"levels": np.zeros(16, bool), "asymmetric": own, "crosstalk": np.ones(16, bool)}[kind],
        ]
    )
    lo = np.concatenate([[0.05], np.zeros(4), np.full(16, -0.05)])
    hi = np.concatenate([[8.0], np.full(4, 0.3), np.full(16, 0.4)])
    cache: dict[float, np.ndarray] = {}

    def objective(z: np.ndarray) -> float:
        x = x0.copy()
        x[free] = z
        key = float(x[0])
        if key not in cache:
            if len(cache) > 400:
                cache.clear()
            cache[key] = t.probabilities(scale=key, rows=rows, raw=True)
        p = cache[key] @ readout_of(x).T
        return -float((counts[rows] * np.log(np.clip(p, wn.EPS, None))).sum())

    r = minimize(
        objective,
        x0[free],
        method="L-BFGS-B",
        bounds=list(zip(lo[free], hi[free])),
        options={"maxiter": 300, "ftol": 1e-10},
    )
    x = x0.copy()
    x[free] = r.x
    return x


def readout_of(x: np.ndarray) -> np.ndarray:
    # row w of the 4x4 block: how wire w's flip probability depends on each wire's state
    return readout_matrix(x[1:5], x[5:21].reshape(N, N))


def white_fit(ideal: np.ndarray, counts: np.ndarray, rows: np.ndarray) -> float:
    fam = wn.FGRID[:, None, None] * ideal[rows] + (1 - wn.FGRID[:, None, None]) / DIM
    return float(
        wn.FGRID[np.einsum("ck,fck->f", counts[rows], np.log(np.clip(fam, wn.EPS, None))).argmax()]
    )


def loglik(p: np.ndarray, counts: np.ndarray) -> float:
    return float((counts * np.log(np.clip(p, wn.EPS, None))).sum())


def analyse(
    label: str, details: dict, indices: list[int], folds: np.ndarray, jacobian: bool
) -> dict:
    t0 = time.time()
    t = Template(details, indices)
    counts = np.array(
        [
            [details["executables"][i]["counts"].get(format(k, "04b"), 0) for k in range(DIM)]
            for i in indices
        ],
        dtype=float,
    )
    shots = int(counts[0].sum())
    ideal = t.probabilities(scale=None)

    # checks: batch simulator against fastsim (noise only) and against the slow reference (coherent terms)
    worst = 0.0
    for j in (0, len(indices) // 2, len(indices) - 1):
        prog = fastsim.program_from_qasm(details, indices[j], compiled=True, noise=t.noise)
        for s in (1.0, 2.5):
            worst = max(
                worst,
                float(
                    np.abs(
                        prog.probabilities(s) - t.probabilities(scale=s, rows=np.array([j]))[0]
                    ).max()
                ),
            )
    xr = np.concatenate([[1.7], RNG.normal(0, 0.2, 8), RNG.normal(0, 0.05, 4)])
    ref = reference_single(t, details, indices[1], **unpack(xr))
    worst_coh = float(np.abs(ref - t.probabilities(rows=np.array([1]), **unpack(xr))[0]).max())
    assert worst < 1e-10 and worst_coh < 1e-10, (worst, worst_coh)

    all_rows = np.arange(len(indices))
    x0 = np.concatenate([[1.0], np.zeros(12)])
    out: dict = {
        "label": label,
        "circuits": len(indices),
        "shots": shots,
        "pairs": [list(p) for p in t.pairs],
        "physical_qubit_of_wire": details["physical_qubit_of_wire"],
        "checks": {
            "batch vs fastsim": worst,
            "batch vs one-circuit reference with coherent terms": worst_coh,
        },
        "models": {},
    }
    held = {}  # model -> out-of-fold predicted probabilities [circuits, 16]
    out["models"]["published"] = {
        "n_params": 0,
        "loglik_in_sample": loglik(t.probabilities(), counts),
        "loglik_held_out": loglik(t.probabilities(), counts),
    }
    f_all = white_fit(ideal, counts, all_rows)
    pred = np.zeros_like(ideal)
    for k in (0, 1):
        f_k = white_fit(ideal, counts, np.flatnonzero(folds != k))
        pred[folds == k] = f_k * ideal[folds == k] + (1 - f_k) / DIM
    held["white"] = pred
    out["models"]["white"] = {
        "n_params": 1,
        "f": f_all,
        "loglik_in_sample": loglik(f_all * ideal + (1 - f_all) / DIM, counts),
        "loglik_held_out": loglik(pred, counts),
    }
    x_scale_full = None
    for name, blocks in MODELS.items():
        if os.environ.get("COHERENT_FIT_SKIP_COHERENT") == "1" and name != "scale":
            continue
        start = x0 if x_scale_full is None else x_scale_full
        x_full = fit(
            t, counts, all_rows, blocks, start, n_starts=3 if name == "scale + all coherent" else 1
        )
        if name == "scale":
            x_scale_full = x_full
        pred = np.zeros_like(ideal)
        fold_params = []
        for k in (0, 1):
            train, test = np.flatnonzero(folds != k), np.flatnonzero(folds == k)
            # start from the one-factor fit, not from x_full: that would let the test half leak in
            x_k = fit(t, counts, train, blocks, start)
            pred[test] = t.probabilities(rows=test, **unpack(x_k))
            fold_params.append(x_k.tolist())
        held[name] = pred
        u = unpack(x_full)
        out["models"][name] = {
            "n_params": int(1 + 4 * sum(blocks[1:])),
            "loglik_in_sample": -nll(x_full, t, counts, all_rows),
            "loglik_held_out": loglik(pred, counts),
            "scale": u["scale"],
            "cz_phase_deg": np.degrees(u["cz_phase"]).round(2).tolist(),
            "local_phase_deg": np.degrees(u["local_phase"]).round(2).tolist(),
            "over_rotation_pct": (100 * u["over_rot"]).round(2).tolist(),
            "fold_params": fold_params,
        }
    for name, kind in (
        ("scale + readout levels", "levels"),
        ("scale + asymmetric readout", "asymmetric"),
        ("scale + readout crosstalk", "crosstalk"),
    ):
        x_full = fit_readout(t, counts, all_rows, float(x_scale_full[0]), kind)
        pred = np.zeros_like(ideal)
        fold_params = []
        for k in (0, 1):
            train, test = np.flatnonzero(folds != k), np.flatnonzero(folds == k)
            x_k = fit_readout(t, counts, train, float(x_scale_full[0]), kind)
            pred[test] = (
                t.probabilities(scale=float(x_k[0]), rows=test, raw=True) @ readout_of(x_k).T
            )
            fold_params.append(x_k.tolist())
        held[name] = pred
        p_in = t.probabilities(scale=float(x_full[0]), raw=True) @ readout_of(x_full).T
        out["models"][name] = {
            "n_params": {"levels": 5, "asymmetric": 9, "crosstalk": 21}[kind],
            "loglik_in_sample": loglik(p_in, counts),
            "loglik_held_out": loglik(pred, counts),
            "scale": float(x_full[0]),
            "readout_flip_pct": (100 * x_full[1:5]).round(2).tolist(),
            "published_readout_flip_pct": [
                round(100 * t.noise["readout_bitflip"][w], 2) for w in range(N)
            ],
            "state_dependence_pct_row_wire_col_state_of_wire": (100 * x_full[5:21].reshape(N, N))
            .round(2)
            .tolist(),
            "fold_state_dependence_pct": [
                (100 * np.array(fp[5:21]).reshape(N, N)).round(1).tolist() for fp in fold_params
            ],
            "fold_scale": [fp[0] for fp in fold_params],
        }
    base = out["models"]["scale"]["loglik_held_out"]
    for m in out["models"].values():
        m["held_out_minus_scale"] = m["loglik_held_out"] - base
    out["saturated_loglik"] = loglik(counts / counts.sum(axis=1, keepdims=True), counts)

    if jacobian:  # circuits come in (up, down) pairs per angle; compare the device Jacobian with each model's prediction
        z1 = wn.SIGN[:N]

        def jac(p: np.ndarray) -> np.ndarray:
            z = p @ z1.T
            return np.swapaxes((z[..., 0::2, :] - z[..., 1::2, :]) / 2.0, -1, -2)

        jx, jd = jac(ideal), jac(counts / shots)

        def stats(j: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
            dot = (j * jx).sum(axis=(-1, -2))
            s = dot / (jx * jx).sum()
            left = ((j - np.asarray(s)[..., None, None] * jx) ** 2).sum(axis=(-1, -2))
            return s, left, dot / np.sqrt((j * j).sum(axis=(-1, -2)) * (jx * jx).sum())

        s_d, left_d, cos_d = stats(jd)
        out["jacobian"] = {
            "device": {"s": float(s_d), "left_over": float(left_d), "cosine": float(cos_d)},
            "models": {},
        }
        for name in (
            "white",
            "scale",
            "scale + cz phase",
            "scale + local phase",
            "scale + over-rotation",
            "scale + all coherent",
            "scale + readout levels",
            "scale + asymmetric readout",
            "scale + readout crosstalk",
        ):
            if name not in held:
                continue
            p = held[name]
            s0, left0, cos0 = stats(jac(p))
            pn = np.clip(p, 0, None)
            pn = pn / pn.sum(axis=1, keepdims=True)
            sim = np.stack([RNG.multinomial(shots, q, size=2000) for q in pn], axis=1) / shots
            s_s, left_s, cos_s = stats(jac(sim))
            # distance between the device Jacobian and the model's own, against what sampling leaves
            dist_d = float(((jd - jac(p)) ** 2).sum())
            dist_s = ((jac(sim) - jac(p)) ** 2).sum(axis=(-1, -2))
            out["jacobian"]["models"][name] = {
                "s_no_sampling": float(s0),
                "left_over_no_sampling": float(left0),
                "cosine_no_sampling": float(cos0),
                "left_over_with_sampling_95": [
                    float(np.percentile(left_s, 2.5)),
                    float(np.percentile(left_s, 97.5)),
                ],
                "left_over_with_sampling_mean": float(left_s.mean()),
                "p_device_left_over": float((1 + (left_s >= left_d).sum()) / 2001),
                "cosine_with_sampling_95": [
                    float(np.percentile(cos_s, 2.5)),
                    float(np.percentile(cos_s, 97.5)),
                ],
                "device_minus_model_sq": dist_d,
                "device_minus_model_sq_sampling_95": [
                    float(np.percentile(dist_s, 2.5)),
                    float(np.percentile(dist_s, 97.5)),
                ],
                "p_device_minus_model": float((1 + (dist_s >= dist_d).sum()) / 2001),
            }
    out["seconds"] = round(time.time() - t0, 1)
    return out


def main() -> None:
    results = []
    jobs = []
    for f in sorted(glob.glob(str(REPO / "results/phase4/gradient/*.gradient.tasks.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        det = dict(d["tasks"][1])  # the 56 shifted circuits: (up, down) for each of the 28 angles
        det["calibration"] = d["calibration"]
        idx = list(range(len(det["executables"])))
        folds = np.array([(i // 2) % 2 for i in idx])  # both circuits of an angle stay together
        jobs.append((f"{d['backend']} gradient, 56 shifted circuits", det, idx, folds, True))
    for pattern in (
        "results/phase3/cepheus_forward/*18-41-40*.task_details.json",
        "results/phase3/garnet_forward/*06-08-10*.task_details.json",
    ):
        (f,) = glob.glob(str(REPO / pattern))
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        idx = list(range(len(d["executables"])))
        keys = [json.dumps(d["executables"][i]["inputs"], sort_keys=True) for i in idx]
        order = {k: n for n, k in enumerate(sorted(set(keys)))}
        folds = np.array([order[k] % 2 for k in keys])  # repeats of one input stay together
        jobs.append(
            (f"{d['backend']} forward, 52 circuits ({len(order)} distinct)", d, idx, folds, False)
        )
    for label, det, idx, folds, jacobian in jobs:
        if ONLY not in label:
            continue
        r = analyse(label, det, idx, folds, jacobian)
        results.append(r)
        print(
            f"\n== {r['label']}  wires->qubits {r['physical_qubit_of_wire']}  cz pairs (wires) {r['pairs']}  ({r['seconds']} s)"
        )
        print("   checks:", {k: f"{v:.1e}" for k, v in r["checks"].items()})
        for name, m in r["models"].items():
            extra = ""
            if "cz_phase_deg" in m:
                extra = (
                    f" | factor {m['scale']:.2f}, cz phase {m['cz_phase_deg']} deg, local phase {m['local_phase_deg']} deg,"
                    f" over-rotation {m['over_rotation_pct']} %"
                )
            elif "readout_flip_pct" in m:
                extra = (
                    f" | factor {m['scale']:.2f}, readout flips {m['readout_flip_pct']} % (published {m['published_readout_flip_pct']}),"
                    f" state dependence {m['state_dependence_pct_row_wire_col_state_of_wire']} %"
                )
            elif "f" in m:
                extra = f" | f {m['f']:.3f}"
            print(
                f"   {name:<22} params {m['n_params']:>2} | in-sample {m['loglik_in_sample']:10.1f} | held-out {m['loglik_held_out']:10.1f}"
                f" ({m['held_out_minus_scale']:+7.1f} vs scale){extra}"
            )
        print(f"   saturated {r['saturated_loglik']:.1f}")
        if "jacobian" in r:
            dj = r["jacobian"]["device"]
            print(
                f"   Jacobian, device: s {dj['s']:.3f}, left over {dj['left_over']:.3f}, cosine {dj['cosine']:.3f}"
            )
            for name, m in r["jacobian"]["models"].items():
                print(
                    f"     {name:<22} s {m['s_no_sampling']:.3f}, left over without sampling {m['left_over_no_sampling']:.3f},"
                    f" with sampling {m['left_over_with_sampling_mean']:.3f} {np.round(m['left_over_with_sampling_95'], 3).tolist()}"
                    f" p={m['p_device_left_over']:.4f} | device-model distance {m['device_minus_model_sq']:.3f}"
                    f" vs sampling {np.round(m['device_minus_model_sq_sampling_95'], 3).tolist()} p={m['p_device_minus_model']:.4f}"
                )
        OUT.write_text(json.dumps({"groups": results}, indent=1), encoding="utf-8")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
