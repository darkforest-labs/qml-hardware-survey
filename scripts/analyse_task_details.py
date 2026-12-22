"""Offline analysis of a `*.task_details.json` file (see `fetch_task_details.py`).

Needs no AWS access. For every executable of the task it computes, on the
Braket SDK's local simulators:

- the ideal outcome distribution of the program that was submitted;
- the ideal distribution of the native program the device compiled it to
  (the two must agree, otherwise the compilation or the wire mapping is off);
- the compiled program with noise taken from the published calibration of the
  physical qubits it ran on;

and compares all three with the counts the device returned.

    python scripts/analyse_task_details.py results/phase3/cepheus_forward/<record>.task_details.json

The calibration noise model is deliberately simple: depolarizing
`3/2 (1 - F)` after every `rx` pulse (Rigetti) or `prx` pulse (IQM) with F the
qubit's simultaneous randomized-benchmarking fidelity, two-qubit depolarizing
`5/4 (1 - F)` after every `cz` with F the pair's CZ fidelity, a bit flip
`1 - F` before readout with F the qubit's readout fidelity, and nothing on
`rz`. RB fidelity is quoted per Clifford, about two pulses, so charging it per
pulse overstates one-qubit error. There is no crosstalk, leakage or idle
decoherence, and readout is treated as symmetric.

`--scan-coherent-errors` adds one coherent error at a time to that model and
fits its size to the counts: a conditional-phase error on one `cz` pair, or a
phase error on one wire after each `cz` that touches it. It answers "would a
single miscalibrated gate explain the difference", nothing more.

`--fit-noise-scale` multiplies every gate-error probability of the model by
one factor and fits that factor to the counts. It answers "does the device
look like the published model with uniformly larger gate errors, and how much
larger".
"""
from __future__ import annotations

import argparse
import ast
import itertools
import json
import math
import operator
import re
from pathlib import Path
from typing import Any

import numpy as np

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _angle(expr: str, inputs: dict[str, float]) -> float:
    """Evaluate an OpenQASM angle such as `pi*(p_2/pi - 1)` without `eval`."""

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            return math.pi if node.id == "pi" else float(inputs[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.operand))
        raise ValueError(f"Unsupported angle expression: {expr!r}")

    return walk(ast.parse(expr, mode="eval").body)


def n_wires(details: dict[str, Any]) -> int:
    return len(details["executables"][0]["measured_qubits"])


def submitted_circuit(details: dict[str, Any], index: int):
    """The submitted program as a Braket circuit on wires 0..n-1."""
    from braket.circuits import Circuit

    inputs = details["executables"][index]["inputs"]
    circuit = Circuit()
    for line in details["submitted_program_openqasm"].splitlines():
        line = line.strip().rstrip(";")
        m = re.fullmatch(r"(rx|ry|rz)\((.+)\) q\[(\d+)\]", line)
        if m:
            getattr(circuit, m.group(1))(int(m.group(3)), _angle(m.group(2), inputs))
            continue
        m = re.fullmatch(r"(cnot|cz) q\[(\d+)\], q\[(\d+)\]", line)
        if m:
            getattr(circuit, m.group(1))(int(m.group(2)), int(m.group(3)))
            continue
        if re.match(r"(rx|ry|rz|cnot|cz|h|x|y|z|s|t|swap)\b", line):
            raise ValueError(f"Unsupported gate in the submitted program: {line!r}")
    return circuit


def calibration_noise(details: dict[str, Any]) -> dict[str, Any]:
    """Noise probabilities per wire and per wire pair from the stored calibration."""
    wire_of = {int(q): int(w) for w, q in details["physical_qubit_of_wire"].items()}
    cal = details["calibration"]
    one, readout, two = {}, {}, {}
    for q, props in cal["qubits"].items():
        w = wire_of[int(q)]
        one[w] = 1.5 * (1 - props["simultaneous_randomized_benchmarking"])
        readout[w] = 1 - props["readout"]
    for pair, gates in cal["pairs"].items():
        a, b = (wire_of[int(x)] for x in pair.split("-"))
        two[frozenset((a, b))] = 1.25 * (1 - gates["CZ"])
    return {"depolarizing_per_rx": one, "two_qubit_depolarizing_per_cz": two, "readout_bitflip": readout}


def compiled_circuit(
    details: dict[str, Any],
    index: int,
    noise: dict[str, Any] | None = None,
    cz_phase_error: tuple[int, int, float] | None = None,
    local_phase_error: tuple[int, float] | None = None,
):
    """The compiled native program on wires 0..n-1, optionally with noise.

    `cz_phase_error=(a, b, delta)` turns every `cz` on wires a, b into a
    controlled phase of `pi + delta`. `local_phase_error=(w, eps)` adds
    `rz(eps)` on wire w after every `cz` that touches it.
    """
    from braket.circuits import Circuit

    inputs = details["executables"][index]["inputs"]
    wire_of = {int(q): int(w) for w, q in details["physical_qubit_of_wire"].items()}
    circuit = Circuit()
    for line in details["compiled_program_openqasm"].splitlines():
        line = line.strip().rstrip(";")
        m = re.fullmatch(r"(rx|rz)\((.+)\) \$(\d+)", line)
        if m:
            w = wire_of[int(m.group(3))]
            getattr(circuit, m.group(1))(w, _angle(m.group(2), inputs))
            if noise and m.group(1) == "rx":
                circuit.depolarizing(w, noise["depolarizing_per_rx"][w])
            continue
        # IQM's native one-qubit gate: a rotation by theta about an axis in
        # the equatorial plane at angle phi, prx(theta, phi) = rz(phi) rx(theta) rz(-phi).
        m = re.fullmatch(r"prx\(([^,]+),\s*([^,]+)\) \$(\d+)", line)
        if m:
            w = wire_of[int(m.group(3))]
            theta, phi = _angle(m.group(1), inputs), _angle(m.group(2), inputs)
            circuit.rz(w, -phi)
            circuit.rx(w, theta)
            circuit.rz(w, phi)
            if noise:
                circuit.depolarizing(w, noise["depolarizing_per_rx"][w])
            continue
        m = re.fullmatch(r"cz \$(\d+),\s*\$(\d+)", line)
        if m:
            a, b = wire_of[int(m.group(1))], wire_of[int(m.group(2))]
            if cz_phase_error and {a, b} == set(cz_phase_error[:2]):
                circuit.cphaseshift(a, b, math.pi + cz_phase_error[2])
            else:
                circuit.cz(a, b)
            if noise:
                circuit.two_qubit_depolarizing(
                    a, b, noise["two_qubit_depolarizing_per_cz"][frozenset((a, b))]
                )
            if local_phase_error and local_phase_error[0] in (a, b):
                circuit.rz(local_phase_error[0], local_phase_error[1])
            continue
        m = re.fullmatch(r"\w+\[(\d+)\] = measure \$(\d+)", line)
        if m:
            if wire_of[int(m.group(2))] != int(m.group(1)):
                raise ValueError(f"Measure statement disagrees with the wire map: {line!r}")
            continue
        if "$" in line:
            raise ValueError(f"Unsupported native instruction: {line!r}")
    if noise:
        for w in range(n_wires(details)):
            circuit.bit_flip(w, noise["readout_bitflip"][w])
    return circuit


def probabilities(circuit, density_matrix: bool = False) -> np.ndarray:
    """Exact outcome probabilities; index bit j (most significant first) is wire j."""
    from braket.devices import LocalSimulator

    circuit = circuit.copy()
    circuit.probability()
    simulator = LocalSimulator("braket_dm" if density_matrix else "braket_sv")
    return np.asarray(simulator.run(circuit, shots=0).result().values[0], dtype=float)


def device_probabilities(details: dict[str, Any], index: int) -> np.ndarray:
    ex = details["executables"][index]
    n = n_wires(details)
    counts = np.array([ex["counts"].get(format(k, f"0{n}b"), 0) for k in range(2**n)], dtype=float)
    return counts / counts.sum()


def z_expectations(probs: np.ndarray) -> np.ndarray:
    """Per-wire <Z> from outcome probabilities."""
    n = int(round(math.log2(len(probs))))
    bits = np.array([[int(ch) for ch in format(k, f"0{n}b")] for k in range(2**n)])
    return (probs[:, None] * (1 - 2 * bits)).sum(axis=0)


def analyse(details: dict[str, Any]) -> dict[str, Any]:
    noise = calibration_noise(details)
    rows = []
    for i, ex in enumerate(details["executables"]):
        p_ideal = probabilities(submitted_circuit(details, i))
        p_compiled = probabilities(compiled_circuit(details, i))
        p_model = probabilities(compiled_circuit(details, i, noise), density_matrix=True)
        p_device = device_probabilities(details, i)
        rows.append(
            {
                "index": i,
                "shots": ex["shots"],
                "compiled_vs_submitted_max_dp": float(np.abs(p_ideal - p_compiled).max()),
                "p_ideal": p_ideal,
                "p_model": p_model,
                "p_device": p_device,
                "z_ideal": z_expectations(p_ideal),
                "z_model": z_expectations(p_model),
                "z_device": z_expectations(p_device),
            }
        )
    return {"noise": noise, "executables": rows}


def best_wire_relabelling(result: dict[str, Any]) -> list[tuple[float, tuple[int, ...]]]:
    """Mean total variation distance, device vs model, for every relabelling of the wires.

    If the identity is not the best, suspect the wire order before the device.
    """
    n = int(round(math.log2(len(result["executables"][0]["p_model"]))))
    labels = [format(k, f"0{n}b") for k in range(2**n)]
    scores = []
    for perm in itertools.permutations(range(n)):
        index = [int("".join(lab[perm[j]] for j in range(n)), 2) for lab in labels]
        tvs = []
        for r in result["executables"]:
            relabelled = np.zeros(2**n)
            np.add.at(relabelled, index, r["p_model"])
            tvs.append(0.5 * np.abs(relabelled - r["p_device"]).sum())
        scores.append((float(np.mean(tvs)), perm))
    return sorted(scores)


def scan_coherent_errors(details: dict[str, Any], steps: int = 49) -> dict[str, Any]:
    """Fit one coherent error at a time, on top of the calibration model, to the counts."""
    noise = calibration_noise(details)
    n = n_wires(details)
    counts = [
        np.array([ex["counts"].get(format(k, f"0{n}b"), 0) for k in range(2**n)], dtype=float)
        for ex in details["executables"]
    ]

    def fit(**error: Any) -> tuple[float, list[float], list[np.ndarray]]:
        loglik, tvs, probs = 0.0, [], []
        for i, c in enumerate(counts):
            p = probabilities(compiled_circuit(details, i, noise, **error), density_matrix=True)
            p = np.clip(p, 1e-9, None)
            loglik += float((c * np.log(p)).sum())
            tvs.append(0.5 * float(np.abs(p - c / c.sum()).sum()))
            probs.append(p / p.sum())
        return loglik, tvs, probs

    base_loglik, base_tvs, base_probs = fit()
    grid = np.linspace(-math.pi, math.pi, steps)
    wire_of = {int(q): int(w) for w, q in details["physical_qubit_of_wire"].items()}
    cz_pairs = [tuple(sorted(wire_of[int(x)] for x in k.split("-"))) for k in details["two_qubit_gates_per_pair"]]
    rows = []
    for pair in sorted(cz_pairs):
        best = max(grid, key=lambda g: fit(cz_phase_error=(*pair, float(g)))[0])
        loglik, tvs, _ = fit(cz_phase_error=(*pair, float(best)))
        rows.append({"error": f"conditional phase on cz wires {pair}", "degrees": math.degrees(best),
                     "loglik_gain": loglik - base_loglik, "tv": tvs})
    for w in range(n):
        best = max(grid, key=lambda g: fit(local_phase_error=(w, float(g)))[0])
        loglik, tvs, _ = fit(local_phase_error=(w, float(best)))
        rows.append({"error": f"phase on wire {w} after each of its cz", "degrees": math.degrees(best),
                     "loglik_gain": loglik - base_loglik, "tv": tvs})
    # What sampling alone leaves between a sample and its own distribution.
    rng = np.random.default_rng(0)
    shots = [int(c.sum()) for c in counts]
    floor = np.mean(
        [[0.5 * np.abs(rng.multinomial(s, p) / s - p).sum() for s, p in zip(shots, base_probs)] for _ in range(400)],
        axis=0,
    )
    return {"baseline_tv": base_tvs, "rows": rows, "sampling_floor_tv": floor.tolist()}


def fit_noise_scale(details: dict[str, Any], factors: np.ndarray | None = None) -> dict[str, Any]:
    """Scale the model's gate-error probabilities by one factor and fit it to the counts.

    Readout error is left at its published value. Returns, per factor, the
    log-likelihood of the counts, the RMS of (device - model) <Z> in
    shot-noise units and the mean total variation distance, plus what
    sampling alone would leave at the best factor.
    """
    base = calibration_noise(details)
    n = n_wires(details)
    counts = [
        np.array([ex["counts"].get(format(k, f"0{n}b"), 0) for k in range(2**n)], dtype=float)
        for ex in details["executables"]
    ]
    factors = np.arange(0.5, 5.01, 0.25) if factors is None else factors
    rows, best_probs = [], None
    for factor in factors:
        noise = {
            "depolarizing_per_rx": {w: min(v * factor, 0.75) for w, v in base["depolarizing_per_rx"].items()},
            "two_qubit_depolarizing_per_cz": {
                k: min(v * factor, 0.9375) for k, v in base["two_qubit_depolarizing_per_cz"].items()
            },
            "readout_bitflip": base["readout_bitflip"],
        }
        loglik, tvs, zs, probs = 0.0, [], [], []
        for i, c in enumerate(counts):
            p = probabilities(compiled_circuit(details, i, noise), density_matrix=True)
            p = np.clip(p, 1e-9, None)
            p = p / p.sum()
            shots = c.sum()
            loglik += float((c * np.log(p)).sum())
            tvs.append(0.5 * float(np.abs(p - c / shots).sum()))
            zm, zd = z_expectations(p), z_expectations(c / shots)
            zs.append((zd - zm) / _sigma(zm, int(shots)))
            probs.append(p)
        row = {"factor": float(factor), "loglik": loglik, "tv_mean": float(np.mean(tvs)),
               "z_rms_sigma": float(np.sqrt((np.concatenate(zs) ** 2).mean()))}
        if not rows or loglik > max(r["loglik"] for r in rows):
            best_probs = probs
        rows.append(row)
    best = max(rows, key=lambda r: r["loglik"])
    rng = np.random.default_rng(0)
    floor = np.mean([
        [0.5 * np.abs(rng.multinomial(int(c.sum()), p) / c.sum() - p).sum() for c, p in zip(counts, best_probs)]
        for _ in range(200)
    ])
    return {"rows": rows, "best": best, "sampling_floor_tv_mean": float(floor)}


def _sigma(z: np.ndarray, shots: int) -> np.ndarray:
    return np.sqrt(np.clip(1 - z**2, 1 / shots, None) / shots)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("details", type=Path)
    p.add_argument("--scan-coherent-errors", action="store_true",
                   help="Also fit single coherent errors to the counts (about a minute).")
    p.add_argument("--fit-noise-scale", action="store_true",
                   help="Also fit one factor on all gate-error probabilities to the counts.")
    args = p.parse_args()
    details = json.loads(args.details.read_text(encoding="utf-8"))
    result = analyse(details)
    n = n_wires(details)
    shots = details["executables"][0]["shots"]
    np.set_printoptions(precision=3, suppress=True, linewidth=140)

    task = details["task"]
    print(f"{details['backend']}: {task['executable_count']} executables in one {task['action_type']} task, "
          f"{task['shots_successful']} of {task['shots_requested']} shots")
    print(f"created {task['created_utc']}, ended {task['ended_utc']} ({task['created_to_ended_s'] / 3600:.2f} h)")
    print(f"wires -> physical qubits: {details['physical_qubit_of_wire']}; native gates: {details['native_gate_counts']}")
    noise = result["noise"]
    print("noise model from the stored calibration:")
    print("  depolarizing per rx, by wire:", {w: round(v, 5) for w, v in sorted(noise["depolarizing_per_rx"].items())})
    print("  two-qubit depolarizing per cz, by wire pair:",
          {tuple(sorted(k)): round(v, 5) for k, v in noise["two_qubit_depolarizing_per_cz"].items()})
    print("  readout bit flip, by wire:", {w: round(v, 4) for w, v in sorted(noise["readout_bitflip"].items())})

    def top(probs: np.ndarray) -> str:
        return ", ".join(f"{format(k, f'0{n}b')} {probs[k]:.2f}" for k in np.argsort(-probs)[:4])

    def tv(a: np.ndarray, b: np.ndarray) -> float:
        return 0.5 * float(np.abs(a - b).sum())

    for r in result["executables"]:
        print(f"\ninput {r['index']} ({r['shots']} shots); compiled vs submitted, ideal: "
              f"max |dp| = {r['compiled_vs_submitted_max_dp']:.1e}")
        print("  <Z> ideal :", r["z_ideal"])
        print("  <Z> model :", r["z_model"])
        print("  <Z> device:", r["z_device"])
        print("  top outcomes, ideal :", top(r["p_ideal"]))
        print("  top outcomes, model :", top(r["p_model"]))
        print("  top outcomes, device:", top(r["p_device"]))
        print(f"  total variation distance: device-ideal {tv(r['p_device'], r['p_ideal']):.3f}, "
              f"device-model {tv(r['p_device'], r['p_model']):.3f}, model-ideal {tv(r['p_model'], r['p_ideal']):.3f}")

    zi = np.array([r["z_ideal"] for r in result["executables"]])
    zm = np.array([r["z_model"] for r in result["executables"]])
    zd = np.array([r["z_device"] for r in result["executables"]])
    from_ideal = (zd - zi) / _sigma(zi, shots)
    from_model = (zd - zm) / _sigma(zm, shots)
    big = np.abs(zi) > 0.5
    print(f"\nover the {zi.size} <Z> values, in shot-noise units")
    print(f"  device - ideal: RMS {np.sqrt((from_ideal**2).mean()):.2f}, largest {np.abs(from_ideal).max():.2f}")
    print(f"  device - model: RMS {np.sqrt((from_model**2).mean()):.2f}, largest {np.abs(from_model).max():.2f}")
    print("  (device - model) / sigma, rows = inputs, columns = wires:")
    print(from_model)
    print(f"  mean ratio to ideal where |ideal| > 0.5 ({int(big.sum())} values): "
          f"model {(zm / zi)[big].mean():.3f}, device {(zd / zi)[big].mean():.3f}")
    relabel = best_wire_relabelling(result)
    print(f"  best wire relabelling of the model against the device: {relabel[0][1]} "
          f"(mean total variation distance {relabel[0][0]:.3f}; the identity is {tuple(range(n))})")

    if args.fit_noise_scale:
        fit = fit_noise_scale(details)
        one = next(r for r in fit["rows"] if r["factor"] == 1.0)
        best = fit["best"]
        print("\ngate-error probabilities of the calibration model multiplied by one factor")
        print(f"  factor 1.00 (published): <Z> RMS {one['z_rms_sigma']:.2f} sigma, "
              f"mean total variation distance {one['tv_mean']:.3f}")
        print(f"  best factor {best['factor']:.2f}: <Z> RMS {best['z_rms_sigma']:.2f} sigma, "
              f"mean total variation distance {best['tv_mean']:.3f} "
              f"(sampling alone: {fit['sampling_floor_tv_mean']:.3f}), "
              f"log-likelihood gain {best['loglik'] - one['loglik']:+.1f}")

    if args.scan_coherent_errors:
        scan = scan_coherent_errors(details)
        fmt = lambda xs: " ".join(f"{x:.3f}" for x in xs)  # noqa: E731
        print("\none coherent error at a time, added to the calibration model and fitted to the counts")
        print(f"  total variation distance per input, calibration model alone: {fmt(scan['baseline_tv'])}")
        print(f"  what sampling alone leaves at these shot counts:             {fmt(scan['sampling_floor_tv'])}")
        for row in scan["rows"]:
            print(f"  {row['error']:<40} best {row['degrees']:+6.1f} deg, "
                  f"log-likelihood gain {row['loglik_gain']:+5.1f}, per input: {fmt(row['tv'])}")


if __name__ == "__main__":
    main()
