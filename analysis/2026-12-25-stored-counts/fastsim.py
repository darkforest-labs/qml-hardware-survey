"""A small exact density-matrix simulator for the 4-qubit circuits in this repository.

The Braket SDK's local density-matrix simulator took seconds per circuit on
the machine these analyses were run on, most of it outside the arithmetic. They need
thousands of noisy simulations, so this module walks the same Braket `Circuit`
object (built by `scripts/analyse_task_details.py`) and applies the gates and
noise channels itself with numpy.

Conventions match `analyse_task_details.probabilities`: wire 0 is the most
significant bit of the outcome index. Noise probabilities can be scaled
without rebuilding the circuit: `gate_noise_scale` multiplies every
depolarizing probability (capped as in `fit_noise_scale`), and leaves the
readout bit flips alone.

`check_against_braket` compares with the SDK's simulator; run this file
directly to do that on stored circuits.
"""

from __future__ import annotations

import numpy as np

_I = np.eye(2, dtype=complex)
_X = np.array([[0, 1], [1, 0]], dtype=complex)
_Y = np.array([[0, -1j], [1j, 0]], dtype=complex)
_Z = np.array([[1, 0], [0, -1]], dtype=complex)
_PAULI = (_I, _X, _Y, _Z)


def embed(u: np.ndarray, targets: list[int], n: int) -> np.ndarray:
    """The 2^n x 2^n operator that applies `u` to `targets` (first target most significant in `u`)."""
    k = len(targets)
    full = np.eye(2**n, dtype=complex).reshape((2,) * (2 * n))
    res = np.tensordot(u.reshape((2,) * (2 * k)), full, axes=(list(range(k, 2 * k)), list(targets)))
    return np.moveaxis(res, list(range(k)), list(targets)).reshape(2**n, 2**n)


class Program:
    """A circuit reduced to a list of numpy steps, reusable at any noise scale."""

    def __init__(self, circuit, n: int):
        self.n = n
        self.steps: list[tuple] = []
        cache: dict[tuple, np.ndarray] = {}

        def pauli(targets: tuple[int, ...], idx: tuple[int, ...]) -> np.ndarray:
            key = (targets, idx)
            if key not in cache:
                m = _PAULI[idx[0]]
                for i in idx[1:]:
                    m = np.kron(m, _PAULI[i])
                cache[key] = embed(m, list(targets), n)
            return cache[key]

        for ins in circuit.instructions:
            op, targets = ins.operator, tuple(int(q) for q in ins.target)
            name = type(op).__name__
            if name == "Depolarizing":
                self.steps.append(
                    ("dep1", float(op.probability), [pauli(targets, (i,)) for i in (1, 2, 3)])
                )
            elif name == "TwoQubitDepolarizing":
                paulis = [
                    pauli(targets, (i, j)) for i in range(4) for j in range(4) if (i, j) != (0, 0)
                ]
                self.steps.append(("dep2", float(op.probability), paulis))
            elif name == "BitFlip":
                self.steps.append(("flip", float(op.probability), [pauli(targets, (1,))]))
            elif hasattr(op, "to_matrix") and not name.endswith("Noise"):
                self.steps.append(
                    ("gate", embed(np.asarray(op.to_matrix(), dtype=complex), list(targets), n))
                )
            else:
                raise ValueError(f"unsupported instruction {name}")

    def probabilities(self, gate_noise_scale: float = 1.0) -> np.ndarray:
        dim = 2**self.n
        rho = np.zeros((dim, dim), dtype=complex)
        rho[0, 0] = 1.0
        for step in self.steps:
            kind = step[0]
            if kind == "gate":
                u = step[1]
                rho = u @ rho @ u.conj().T
                continue
            _, p, paulis = step
            if kind == "dep1":
                p = min(p * gate_noise_scale, 0.75)
                w = p / 3
            elif kind == "dep2":
                p = min(p * gate_noise_scale, 0.9375)
                w = p / 15
            else:  # readout bit flip: not scaled
                w = p
            if p == 0.0:
                continue
            acc = np.zeros_like(rho)
            for m in paulis:
                acc += m @ rho @ m  # Paulis are Hermitian
            rho = (1 - p) * rho + w * acc
        return np.clip(np.real(np.diag(rho)), 0.0, None)


def check_against_braket(circuit, n: int, density_matrix: bool) -> float:
    """Largest difference in any outcome probability between this simulator and the SDK's."""
    import analyse_task_details as atd

    return float(
        np.abs(
            Program(circuit, n).probabilities() - atd.probabilities(circuit, density_matrix)
        ).max()
    )


if __name__ == "__main__":
    import glob
    import json
    import sys
    import time
    from pathlib import Path

    repo = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(repo / "scripts"))
    import analyse_task_details as atd

    worst = 0.0
    for f in sorted(glob.glob(str(repo / "results/phase3/**/*.task_details.json"), recursive=True)):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        noise = atd.calibration_noise(d)
        for i in (0, len(d["executables"]) - 1):
            a = check_against_braket(atd.submitted_circuit(d, i), 4, False)
            b = check_against_braket(atd.compiled_circuit(d, i), 4, False)
            c = check_against_braket(atd.compiled_circuit(d, i, noise), 4, True)
            worst = max(worst, a, b, c)
            print(
                f"{Path(f).name[:40]} circuit {i}: submitted {a:.1e}, compiled {b:.1e}, compiled with noise {c:.1e}"
            )
    # scaled noise against a circuit rebuilt at that scale
    scaled = {
        "depolarizing_per_rx": {w: v * 2.5 for w, v in noise["depolarizing_per_rx"].items()},
        "two_qubit_depolarizing_per_cz": {
            k: v * 2.5 for k, v in noise["two_qubit_depolarizing_per_cz"].items()
        },
        "readout_bitflip": noise["readout_bitflip"],
    }
    prog = Program(atd.compiled_circuit(d, 0, noise), 4)
    e = float(
        np.abs(
            prog.probabilities(2.5) - atd.probabilities(atd.compiled_circuit(d, 0, scaled), True)
        ).max()
    )
    worst = max(worst, e)
    t = time.perf_counter()
    for _ in range(50):
        prog.probabilities(1.7)
    print(
        f"noise scaled by 2.5 without rebuilding: {e:.1e}; {1000 * (time.perf_counter() - t) / 50:.1f} ms per noisy simulation"
    )
    print("largest difference overall:", f"{worst:.1e}")
    assert worst < 1e-9


# ---------------------------------------------------------------------------
# The same simulator fed straight from the stored OpenQASM text, so that an
# analysis needs numpy only (no Braket SDK, PennyLane or torch in memory).
# The parsing mirrors `submitted_circuit` and `compiled_circuit` in
# `scripts/analyse_task_details.py`; `gradient_tests.py` checks the result
# against numbers that were computed through the Braket circuit objects.


def _rx(t: float) -> np.ndarray:
    c, s = np.cos(t / 2), np.sin(t / 2)
    return np.array([[c, -1j * s], [-1j * s, c]], dtype=complex)


def _ry(t: float) -> np.ndarray:
    c, s = np.cos(t / 2), np.sin(t / 2)
    return np.array([[c, -s], [s, c]], dtype=complex)


def _rz(t: float) -> np.ndarray:
    return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]], dtype=complex)


_CNOT = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]], dtype=complex)
_CZ = np.diag([1, 1, 1, -1]).astype(complex)
_ROT = {"rx": _rx, "ry": _ry, "rz": _rz}
_PAULI_FULL: dict[tuple, np.ndarray] = {}


def _pauli_full(targets: tuple[int, ...], idx: tuple[int, ...], n: int) -> np.ndarray:
    key = (targets, idx, n)
    if key not in _PAULI_FULL:
        m = _PAULI[idx[0]]
        for i in idx[1:]:
            m = np.kron(m, _PAULI[i])
        _PAULI_FULL[key] = embed(m, list(targets), n)
    return _PAULI_FULL[key]


def program_from_qasm(
    details: dict, index: int, compiled: bool, noise: dict | None = None
) -> Program:
    """A `Program` for executable `index` of a task-details dict, from its OpenQASM text.

    `compiled=False`: the submitted program on wires 0..n-1 (no noise).
    `compiled=True`: the native program the device ran, mapped back to wires, with the
    calibration noise of `analyse_task_details.calibration_noise` if `noise` is given.
    """
    import re

    import analyse_task_details as atd  # numpy only at import; used for its angle parser

    inputs = details["executables"][index]["inputs"]
    n = len(details["executables"][index]["measured_qubits"])
    prog = Program.__new__(Program)
    prog.n, prog.steps = n, []

    def gate(u: np.ndarray, targets: list[int]) -> None:
        prog.steps.append(("gate", embed(u, targets, n)))

    def dep1(w: int) -> None:
        prog.steps.append(
            (
                "dep1",
                float(noise["depolarizing_per_rx"][w]),
                [_pauli_full((w,), (i,), n) for i in (1, 2, 3)],
            )
        )

    if not compiled:
        for line in details["submitted_program_openqasm"].splitlines():
            line = line.strip().rstrip(";")
            m = re.fullmatch(r"(rx|ry|rz)\((.+)\) q\[(\d+)\]", line)
            if m:
                gate(_ROT[m.group(1)](atd._angle(m.group(2), inputs)), [int(m.group(3))])
                continue
            m = re.fullmatch(r"(cnot|cz) q\[(\d+)\], q\[(\d+)\]", line)
            if m:
                gate(_CNOT if m.group(1) == "cnot" else _CZ, [int(m.group(2)), int(m.group(3))])
                continue
            if re.match(r"(rx|ry|rz|cnot|cz|h|x|y|z|s|t|swap)\b", line):
                raise ValueError(f"unsupported gate in the submitted program: {line!r}")
        return prog

    wire_of = {int(q): int(w) for w, q in details["physical_qubit_of_wire"].items()}
    for line in details["compiled_program_openqasm"].splitlines():
        line = line.strip().rstrip(";")
        m = re.fullmatch(r"(rx|rz)\((.+)\) \$(\d+)", line)
        if m:
            w = wire_of[int(m.group(3))]
            gate(_ROT[m.group(1)](atd._angle(m.group(2), inputs)), [w])
            if noise and m.group(1) == "rx":
                dep1(w)
            continue
        m = re.fullmatch(r"prx\(([^,]+),\s*([^,]+)\) \$(\d+)", line)
        if m:  # prx(theta, phi) = rz(phi) rx(theta) rz(-phi)
            w = wire_of[int(m.group(3))]
            theta, phi = atd._angle(m.group(1), inputs), atd._angle(m.group(2), inputs)
            gate(_rz(phi) @ _rx(theta) @ _rz(-phi), [w])
            if noise:
                dep1(w)
            continue
        m = re.fullmatch(r"cz \$(\d+),\s*\$(\d+)", line)
        if m:
            a, b = wire_of[int(m.group(1))], wire_of[int(m.group(2))]
            gate(_CZ, [a, b])
            if noise:
                paulis = [
                    _pauli_full((a, b), (i, j), n)
                    for i in range(4)
                    for j in range(4)
                    if (i, j) != (0, 0)
                ]
                prog.steps.append(
                    (
                        "dep2",
                        float(noise["two_qubit_depolarizing_per_cz"][frozenset((a, b))]),
                        paulis,
                    )
                )
            continue
        m = re.fullmatch(r"\w+\[(\d+)\] = measure \$(\d+)", line)
        if m:
            if wire_of[int(m.group(2))] != int(m.group(1)):
                raise ValueError(f"measure statement disagrees with the wire map: {line!r}")
            continue
        if "$" in line:
            raise ValueError(f"unsupported native instruction: {line!r}")
    if noise:
        for w in range(n):
            prog.steps.append(
                ("flip", float(noise["readout_bitflip"][w]), [_pauli_full((w,), (1,), n)])
            )
    return prog
