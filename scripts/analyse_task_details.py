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
`3/2 (1 - F)` after every `rx` pulse with F the qubit's simultaneous
randomized-benchmarking fidelity, two-qubit depolarizing `5/4 (1 - F)` after
every `cz` with F the pair's CZ fidelity, a bit flip `1 - F` before readout
with F the qubit's readout fidelity, and nothing on `rz`. RB fidelity is
quoted per Clifford, about two pulses, so charging it per pulse overstates
one-qubit error. There is no crosstalk, leakage or idle decoherence.
"""
from __future__ import annotations

import argparse
import ast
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


def compiled_circuit(details: dict[str, Any], index: int, noise: dict[str, Any] | None = None):
    """The compiled native program on wires 0..n-1, optionally with noise."""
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
        m = re.fullmatch(r"cz \$(\d+),\s*\$(\d+)", line)
        if m:
            a, b = wire_of[int(m.group(1))], wire_of[int(m.group(2))]
            circuit.cz(a, b)
            if noise:
                circuit.two_qubit_depolarizing(
                    a, b, noise["two_qubit_depolarizing_per_cz"][frozenset((a, b))]
                )
            continue
        m = re.fullmatch(r"c\[(\d+)\] = measure \$(\d+)", line)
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


def _sigma(z: np.ndarray, shots: int) -> np.ndarray:
    return np.sqrt(np.clip(1 - z**2, 1 / shots, None) / shots)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("details", type=Path)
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


if __name__ == "__main__":
    main()
