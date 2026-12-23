"""Offline analysis of a hardware gradient (see `qmlsurvey.gradient`).

Needs no AWS access. It reads a `*.gradient.json` record and the
`*.gradient.tasks.json` file saved next to it by
`fetch_task_details.py --all-tasks`, which holds the counts of the forward
circuit and of every shifted circuit. From those counts alone it rebuilds:

- the forward expectation values;
- the Jacobian of the four expectation values with respect to the 28 circuit
  angles, by the parameter-shift rule: (shifted up - shifted down) / 2;
- the gradient of the loss with respect to all trainable parameters, by the
  chain rule through the classical encoder and decoder.

The rebuilt loss gradient must equal the one in the record: the record was
computed by PennyLane and PyTorch during the run, this by hand afterwards.
The Jacobian, which the record does not hold, is then compared with the exact
one, which shows where the device's gradient departs from the exact gradient:
in the forward values, or in the derivatives.

    python scripts/analyse_gradient.py results/phase4/gradient/<record>.gradient.json
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn

from qmlsurvey.backends import get_device
from qmlsurvey.model import HybridModel
from qmlsurvey.runner import REFERENCE_BACKEND, _param_sha256, _train
from qmlsurvey.tasks import TASKS

SHIFT = math.pi / 2


def tasks_path(record_path: Path) -> Path:
    return record_path.with_name(record_path.stem + ".tasks.json")


def z_from_counts(executable: dict[str, Any]) -> np.ndarray:
    """Per-wire <Z> from one executable's counts; character j of an outcome is wire j."""
    n = len(executable["measured_qubits"])
    z, shots = np.zeros(n), 0
    for outcome, count in executable["counts"].items():
        z += count * np.array([1.0 - 2.0 * int(ch) for ch in outcome])
        shots += count
    return z / shots


def _angles(executable: dict[str, Any]) -> np.ndarray:
    inputs = executable["inputs"]
    return np.array([inputs[k] for k in sorted(inputs, key=lambda k: int(k.split("_")[1]))])


def forward_and_jacobian(tasks: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(circuit angles, forward <Z>, Jacobian d<Z_j>/d angle_k) from the two tasks' counts.

    The first task holds the forward circuit. The second holds, for each angle
    in turn, the circuit with that angle shifted up by pi/2 and then down.
    """
    forward_task, shifted_task = tasks["tasks"]
    (forward,) = forward_task["executables"]
    theta = _angles(forward)
    shifted = shifted_task["executables"]
    if len(shifted) != 2 * len(theta):
        raise ValueError(f"expected {2 * len(theta)} shifted circuits, found {len(shifted)}")
    jacobian = np.zeros((len(forward["measured_qubits"]), len(theta)))
    for k in range(len(theta)):
        up, down = shifted[2 * k], shifted[2 * k + 1]
        for executable, sign in ((up, 1.0), (down, -1.0)):
            expected = theta.copy()
            expected[k] += sign * SHIFT
            if not np.allclose(_angles(executable), expected, atol=1e-9):
                raise ValueError(f"shifted circuit for angle {k} is not the forward circuit +/- pi/2")
        jacobian[:, k] = (z_from_counts(up) - z_from_counts(down)) / 2.0
    return theta, z_from_counts(forward), jacobian


def model_of(record: dict[str, Any]):
    """The model at the weights the record's gradient was taken at, and its input."""
    torch.manual_seed(record["seed"])
    Xtr, ytr, Xte, yte, meta = TASKS[record["task"]].load(seed=record["seed"])
    model = HybridModel(
        device=get_device(REFERENCE_BACKEND, wires=record["n_qubits"], shots=None),
        in_features=meta["in_features"], out_features=meta["out_features"],
        n_qubits=record["n_qubits"], n_layers=record["n_layers"],
    )
    if record["weights"] == "trained":
        _train(model, Xtr, ytr, Xte, yte, epochs=record["reference_training_epochs"], lr=0.05)
    if _param_sha256(model) != record["weights_sha256"]:
        raise ValueError("could not reproduce the weights the record was taken at")
    i = record["input_index"]
    return model, Xtr[i : i + 1], ytr[i : i + 1]


def circuit_angles(model: HybridModel, x: torch.Tensor) -> torch.Tensor:
    """The 28 circuit angles in the order the circuit applies them, as a
    differentiable function of the model's parameters."""
    encoded = torch.tanh(model.encoder(x)).reshape(-1)
    return torch.cat([math.pi * encoded, model.quantum_weights.reshape(-1)])


def loss_gradient_from(
    model: HybridModel, x: torch.Tensor, y: torch.Tensor, z: np.ndarray, jacobian: np.ndarray
) -> tuple[float, dict[str, list[float]]]:
    """The loss and its gradient, given the circuit's outputs and Jacobian as numbers.

    The circuit is replaced by its first-order expansion around the current
    angles, which has exactly the value `z` and the derivative `jacobian`.
    """
    model.zero_grad()
    theta = circuit_angles(model, x)
    out = torch.tensor(z) + torch.tensor(jacobian) @ (theta.double() - theta.double().detach())
    loss = nn.CrossEntropyLoss()(model.decoder(out.to(theta.dtype).unsqueeze(0)), y)
    loss.backward()
    return float(loss.detach()), {
        name: [float(v) for v in p.grad.reshape(-1)] for name, p in model.named_parameters()
    }


def exact_forward_and_jacobian(model: HybridModel, x: torch.Tensor) -> tuple[np.ndarray, np.ndarray]:
    """The same two quantities from the analytic simulator."""
    theta0 = circuit_angles(model, x).detach().double()
    n = model.n_qubits

    def circuit(theta: torch.Tensor) -> torch.Tensor:
        out = model._qnode(theta[:n].unsqueeze(0) / math.pi, theta[n:].reshape(model.quantum_weights.shape))
        return torch.stack([o.reshape(()) for o in out]).double()

    jacobian = torch.autograd.functional.jacobian(circuit, theta0)
    return circuit(theta0).detach().numpy(), jacobian.detach().numpy()


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(a.ravel() @ b.ravel() / (np.linalg.norm(a) * np.linalg.norm(b)))


def analyse(record: dict[str, Any], tasks: dict[str, Any]) -> dict[str, Any]:
    model, x, y = model_of(record)
    theta, z, jacobian = forward_and_jacobian(tasks)
    if not np.allclose(theta, circuit_angles(model, x).detach().numpy(), atol=1e-5):
        raise ValueError("the forward circuit's angles are not the model's")
    loss, gradient = loss_gradient_from(model, x, y, z, jacobian)
    z_exact, j_exact = exact_forward_and_jacobian(model, x)
    n = model.n_qubits
    shots = tasks["tasks"][0]["executables"][0]["shots"]
    # One Jacobian entry is half the difference of two <Z> estimates.
    sigma = math.sqrt(2.0) / (2.0 * math.sqrt(shots))
    return {
        "loss": loss,
        "gradient": gradient,
        "forward": {"device": z.tolist(), "exact": z_exact.tolist(),
                    "max_abs_difference": float(np.abs(z - z_exact).max())},
        "jacobian": {
            "device": jacobian.tolist(),
            "exact": j_exact.tolist(),
            "cosine": _cosine(jacobian, j_exact),
            "norm_ratio": float(np.linalg.norm(jacobian) / np.linalg.norm(j_exact)),
            "cosine_encoding_angles": _cosine(jacobian[:, :n], j_exact[:, :n]),
            "norm_ratio_encoding_angles": float(np.linalg.norm(jacobian[:, :n]) / np.linalg.norm(j_exact[:, :n])),
            "cosine_circuit_weights": _cosine(jacobian[:, n:], j_exact[:, n:]),
            "norm_ratio_circuit_weights": float(np.linalg.norm(jacobian[:, n:]) / np.linalg.norm(j_exact[:, n:])),
            "shot_noise_sigma_per_entry_upper_bound": sigma,
            "rms_difference": float(np.sqrt(((jacobian - j_exact) ** 2).mean())),
            "rms_difference_over_sigma": float(np.sqrt(((jacobian - j_exact) ** 2).mean()) / sigma),
        },
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("record", type=Path, help="A *.gradient.json record with its *.gradient.tasks.json next to it.")
    args = p.parse_args()
    record = json.loads(args.record.read_text(encoding="utf-8"))
    tasks = json.loads(tasks_path(args.record).read_text(encoding="utf-8"))
    out = analyse(record, tasks)
    stored = np.concatenate([np.asarray(v) for v in record["device"]["gradient"].values()])
    rebuilt = np.concatenate([np.asarray(v) for v in out["gradient"].values()])
    print(f"{record['backend']}: {record['circuits']['total']} circuits x {record['shots']} shots, "
          f"{len(tasks['tasks'])} tasks, physical qubits {tasks['tasks'][0]['physical_qubit_of_wire']}")
    print(f"loss gradient rebuilt from the raw counts vs the record: largest difference "
          f"{np.abs(stored - rebuilt).max():.2e} (loss {out['loss']:.4f} vs {record['device']['loss']:.4f})")
    f, j = out["forward"], out["jacobian"]
    print("forward <Z>, device:", np.round(f["device"], 3).tolist(), "| exact:", np.round(f["exact"], 3).tolist())
    print(f"Jacobian (4 outputs x 28 angles): cosine with exact {j['cosine']:.3f}, norm ratio {j['norm_ratio']:.3f}")
    print(f"  encoding angles (4): cosine {j['cosine_encoding_angles']:.3f}, norm ratio {j['norm_ratio_encoding_angles']:.3f}")
    print(f"  circuit weights (24): cosine {j['cosine_circuit_weights']:.3f}, norm ratio {j['norm_ratio_circuit_weights']:.3f}")
    print(f"  RMS difference per entry {j['rms_difference']:.4f}; shot noise alone gives at most "
          f"{j['shot_noise_sigma_per_entry_upper_bound']:.4f} ({j['rms_difference_over_sigma']:.2f} times that)")


if __name__ == "__main__":
    main()
