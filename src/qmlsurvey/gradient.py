"""One loss gradient through a backend, compared with the exact gradient.

Roadmap Phase 4 asks one question: does a parameter-shift gradient taken on a
QPU point the same way as the exact one? This module takes ONE gradient: one
training input, a forward pass and one parameter-shift backward pass on
``--backend``, through the same model and the same PennyLane path that
training uses. Nothing is trained on the backend.

What it costs. For one input that is ``1 + 2P`` circuit executions, with
``P = model.n_shift_params`` (28 for the reference config, so 57 circuits).
The forward pass is one batch of one circuit and the backward pass one batch
of ``2P`` circuits. On a QPU that supports Braket program sets the plugin
sends each batch as one task, so the price is two task fees plus the shots.
That is estimated here, checked against the installed plugin before anything
is submitted, and capped by ``--max-cost-usd`` exactly as in the runner.

What is compared. The record holds three gradients of the same loss at the
same weights and input:

* ``analytic``: exact, on ``default.qubit`` without shots;
* ``device``: the one taken on ``--backend``;
* ``shot_noise_reference``: the same procedure repeated on ``default.qubit``
  at the same shot count, which shows what sampling alone does.

The loss gradient has one entry per trainable parameter (54 for the
reference config). The decoder's entries depend on the device only through
the forward expectation values; the circuit weights' and the encoder's also
need the shifted circuits.

    python -m qmlsurvey.gradient --backend default.qubit --task parity --shots 200
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pennylane as qml
import torch
from torch import nn

from . import __version__
from .backends import describe, device_snapshot, get_device, plugin_bundles_program_sets
from .catalog import estimate_cost_usd
from .model import HybridModel, n_shift_params
from .runner import (
    REFERENCE_BACKEND,
    RESULTS_DIR,
    _braket_billing,
    _collect_package_versions,
    _confirm_cost,
    _git_info,
    _hardware_info,
    _open_receipt,
    _param_sha256,
    _receipt_device,
    _train,
    default_manifest_dir,
)
from .tasks import TASKS
from .timing import timed_braket_tracker

GRADIENT_KIND = "gradient_record"
GRADIENT_RECORD_VERSION = 1
# Parameter groups the comparison is reported for, by name prefix.
GROUPS = {"quantum_weights": ("quantum_weights",), "encoder": ("encoder.",), "decoder": ("decoder.",)}


def circuits_per_gradient(n_qubits: int, n_layers: int) -> tuple[int, int]:
    """(forward, backward) circuit executions for one input: 1 and 2P."""
    return 1, 2 * n_shift_params(n_qubits, n_layers)


def estimate_gradient_cost(
    backend: str, shots: int, n_qubits: int, n_layers: int, snapshot: dict[str, Any] | None
) -> dict[str, Any]:
    """Cost of one gradient on `backend`, and how many Braket tasks it assumes.

    A QPU whose snapshot shows program-set limits that both batches fit is
    priced as two tasks (one per batch). Everything else is priced as one task
    per circuit, which for a QPU is an upper bound.
    """
    forward, backward = circuits_per_gradient(n_qubits, n_layers)
    circuits = forward + backward
    info = describe(backend)
    if info.kind == "local_sim":
        return {"cost_usd": 0.0, "circuits": circuits, "aws_tasks": 0, "upper_bound_usd": None}
    upper = estimate_cost_usd(backend, shots, n_tasks=circuits)
    limits = (snapshot or {}).get("program_set") or {}
    max_executables, max_total_shots = limits.get("max_executables"), limits.get("max_total_shots")
    fits = (
        info.kind == "qpu"
        and bool(max_executables)
        and backward <= max_executables
        and (not max_total_shots or backward * shots <= max_total_shots)
    )
    if not fits:
        return {"cost_usd": upper, "circuits": circuits, "aws_tasks": circuits, "upper_bound_usd": None}
    cost = sum(
        estimate_cost_usd(backend, shots, n_tasks=n, program_set_executables=int(max_executables))
        for n in (forward, backward)
    )
    return {"cost_usd": cost, "circuits": circuits, "aws_tasks": 2, "upper_bound_usd": upper}


def loss_gradient(model: HybridModel, x: torch.Tensor, y: torch.Tensor) -> dict[str, Any]:
    """One forward pass and one backward pass. Returns the loss, the forward
    expectation values and the gradient by parameter name."""
    model.zero_grad()
    z = model.expvals(x)
    loss = nn.CrossEntropyLoss()(model.decoder(z), y)
    loss.backward()
    return {
        "loss": float(loss.detach()),
        "expvals": [float(v) for v in z.detach().reshape(-1)],
        "gradient": {
            name: [float(v) for v in p.grad.reshape(-1)] for name, p in model.named_parameters()
        },
    }


def _flat(gradient: dict[str, list[float]], prefixes: tuple[str, ...] | None = None) -> np.ndarray:
    parts = [v for k, v in gradient.items() if prefixes is None or k.startswith(prefixes)]
    return np.concatenate([np.asarray(p, dtype=float) for p in parts])


def _cosine(a: np.ndarray, b: np.ndarray) -> float | None:
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    return float(a @ b / (na * nb)) if na > 0 and nb > 0 else None


def compare(gradient: dict[str, list[float]], reference: dict[str, list[float]]) -> dict[str, Any]:
    """How `gradient` relates to `reference`: direction, size and signs.

    Cosine and norm ratio are given for all entries and for each parameter
    group. Sign agreement is over the entries whose reference magnitude is at
    least a quarter of the largest: a small entry's sign is mostly noise.
    """
    g, r = _flat(gradient), _flat(reference)
    large = np.abs(r) >= 0.25 * np.abs(r).max() if np.abs(r).max() > 0 else np.zeros_like(r, bool)
    out: dict[str, Any] = {
        "n_entries": int(g.size),
        "cosine": _cosine(g, r),
        "norm": float(np.linalg.norm(g)),
        "norm_ratio": float(np.linalg.norm(g) / np.linalg.norm(r)) if np.linalg.norm(r) > 0 else None,
        "max_abs_difference": float(np.abs(g - r).max()),
        "n_large_entries": int(large.sum()),
        "sign_agreement_large_entries": (
            float((np.sign(g[large]) == np.sign(r[large])).mean()) if large.any() else None
        ),
        "groups": {},
    }
    for name, prefixes in GROUPS.items():
        gg, rr = _flat(gradient, prefixes), _flat(reference, prefixes)
        out["groups"][name] = {
            "n_entries": int(gg.size),
            "cosine": _cosine(gg, rr),
            "norm_ratio": float(np.linalg.norm(gg) / np.linalg.norm(rr)) if np.linalg.norm(rr) > 0 else None,
        }
    return out


def _spread(values: list[float]) -> dict[str, float]:
    a = np.asarray(values, dtype=float)
    return {"mean": float(a.mean()), "min": float(a.min()), "max": float(a.max()), "sd": float(a.std())}


def _on(device, reference: HybridModel, model_kwargs: dict[str, Any]) -> HybridModel:
    """A model on `device` with the reference model's weights. Its own random
    initial weights are discarded without advancing the seeded RNG stream."""
    with torch.random.fork_rng():
        model = HybridModel(device=device, **model_kwargs)
    model.load_state_dict(reference.state_dict())
    return model


def shot_noise_reference(
    reference: HybridModel,
    model_kwargs: dict[str, Any],
    x: torch.Tensor,
    y: torch.Tensor,
    shots: int,
    repeats: int,
    seed: int,
    analytic: dict[str, list[float]],
) -> dict[str, Any]:
    """The same gradient taken `repeats` times on default.qubit at `shots`."""
    # default.qubit takes the seed of its sampler from numpy's global generator
    # when the device is created. Seeding that moment makes the whole sequence
    # of gradients reproducible; the global state is put back afterwards.
    state = np.random.get_state()
    np.random.seed(seed)
    try:
        device = get_device(REFERENCE_BACKEND, wires=model_kwargs["n_qubits"], shots=shots)
    finally:
        np.random.set_state(state)
    model = _on(device, reference, model_kwargs)
    gradients, comparisons = [], []
    for _ in range(repeats):
        gradients.append(loss_gradient(model, x, y)["gradient"])
        comparisons.append(compare(gradients[-1], analytic))
    out: dict[str, Any] = {
        "backend": REFERENCE_BACKEND,
        "shots": shots,
        "repeats": repeats,
        "numpy_seed_at_device_creation": seed,
        "cosine": _spread([c["cosine"] for c in comparisons]),
        "norm_ratio": _spread([c["norm_ratio"] for c in comparisons]),
        "sign_agreement_large_entries": _spread(
            [c["sign_agreement_large_entries"] for c in comparisons]
        ),
        "groups": {
            name: {
                "cosine": _spread([c["groups"][name]["cosine"] for c in comparisons]),
                "norm_ratio": _spread([c["groups"][name]["norm_ratio"] for c in comparisons]),
            }
            for name in GROUPS
        },
        "gradients": gradients,
    }
    return out


def run_gradient(
    backend: str,
    task: str,
    shots: int | None = None,
    seed: int = 0,
    n_qubits: int = 4,
    n_layers: int = 2,
    weights: str = "initial",
    epochs: int = 30,
    lr: float = 0.05,
    input_index: int = 0,
    repeats: int = 20,
    max_cost_usd: float = 0.0,
    assume_yes: bool = False,
    notes: str = "",
    experiment_group: str = "",
    out_dir: Path | None = None,
    manifest_dir: Path | None = None,
    noise: dict[str, float] | None = None,
) -> dict[str, Any]:
    if task not in TASKS:
        raise SystemExit(f"Unknown task {task!r}. Available: {sorted(TASKS)}")
    if weights not in ("initial", "trained"):
        raise SystemExit("--weights must be 'initial' or 'trained'")
    git_info = _git_info()
    torch.manual_seed(seed)
    Xtr, ytr, Xte, yte, meta = TASKS[task].load(seed=seed)
    x, y = Xtr[input_index : input_index + 1], ytr[input_index : input_index + 1]

    info = describe(backend)
    snapshot = device_snapshot(backend)  # {} for local sims; free otherwise.
    forward, backward = circuits_per_gradient(n_qubits, n_layers)
    estimate = estimate_gradient_cost(backend, shots or 0, n_qubits, n_layers, snapshot)
    if info.kind != "local_sim":
        bound = estimate["upper_bound_usd"]
        print(
            f"Cost estimate: ${estimate['cost_usd']:.4f} for {estimate['circuits']} circuits in "
            f"{estimate['aws_tasks']} task(s)"
            + (f"; ${bound:.4f} if they were sent as separate tasks." if bound else ".")
        )
    _confirm_cost(
        backend, estimate["cost_usd"], max_cost_usd, assume_yes,
        n_tasks=estimate["circuits"], snapshot=snapshot, aws_tasks=estimate["aws_tasks"],
    )

    model_kwargs = dict(
        in_features=meta["in_features"], out_features=meta["out_features"],
        n_qubits=n_qubits, n_layers=n_layers,
    )
    # Created at the same point of the seeded RNG stream as the model of a
    # runner record, so the initial weights are the ones those records have.
    reference = HybridModel(
        device=get_device(REFERENCE_BACKEND, wires=n_qubits, shots=None), **model_kwargs
    )
    init_hash = _param_sha256(reference)
    if weights == "trained":
        stats = _train(reference, Xtr, ytr, Xte, yte, epochs=epochs, lr=lr)
        print(f"Reference: trained on {REFERENCE_BACKEND} (analytic), test={stats.final_test_acc:.3f}")
    weights_hash = _param_sha256(reference)
    analytic = loss_gradient(reference, x, y)
    print(
        f"Analytic : loss {analytic['loss']:.4f}, gradient norm "
        f"{np.linalg.norm(_flat(analytic['gradient'])):.4f} over "
        f"{_flat(analytic['gradient']).size} entries"
    )
    reference_block: dict[str, Any] = {}
    if shots and repeats > 0:
        reference_block = shot_noise_reference(
            reference, model_kwargs, x, y, shots, repeats, seed, analytic["gradient"]
        )
        c = reference_block["cosine"]
        print(
            f"Shot noise alone ({repeats} gradients on {REFERENCE_BACKEND} at {shots} shots): "
            f"cosine with analytic mean {c['mean']:.3f}, min {c['min']:.3f}"
        )

    noise = {k: float(v) for k, v in (noise or {}).items() if v}
    device = get_device(backend, wires=n_qubits, shots=shots, noise=noise or None)
    if estimate["upper_bound_usd"] is not None and not plugin_bundles_program_sets(device):
        # Creating the device submits nothing, so stopping here costs nothing.
        sys.exit(
            f"The estimate (${estimate['cost_usd']:.4f}) assumes two program-set tasks, but the "
            "installed Braket plugin will not bundle the batches, which would cost "
            f"${estimate['upper_bound_usd']:.4f}. Nothing was submitted."
        )
    model = _on(device, reference, model_kwargs)

    tracker = None
    try:
        tracker = qml.Tracker(device)
    except Exception:  # noqa: BLE001 — tracking is best-effort.
        tracker = None
    bill_tracker = None
    receipt = None
    if info.kind in ("cloud_sim", "qpu"):
        receipt = _open_receipt(
            manifest_dir or default_manifest_dir(),
            f"{backend}_{task}_gradient",
            {
                "experiment": experiment_group or f"one gradient of {task} on {backend}",
                "written_by": f"qmlsurvey {__version__} gradient",
                "run": {
                    "backend": backend, "backend_kind": info.kind, "task": task,
                    "run_mode": "gradient", "seed": seed, "n_qubits": n_qubits,
                    "n_layers": n_layers, "shots": shots, "weights": weights,
                    "epochs": epochs if weights == "trained" else 0, "lr": lr,
                    "input_index": input_index, "noise": noise, "notes": notes,
                    "weights_sha256": weights_hash,
                    "record_dir": str(out_dir or RESULTS_DIR),
                },
                "git": git_info,
                "estimate": {**estimate, "max_cost_usd": max_cost_usd},
                "device": _receipt_device(snapshot),
            },
        )
        print(f"Receipt  : {receipt.path} (lists each task as it is created)")
        try:
            bill_tracker = timed_braket_tracker(
                receipt=receipt,
                label=f"one gradient: {forward} forward and {backward} shifted circuits x {shots} shots",
            )
        except Exception:  # noqa: BLE001 — optional dependency.
            bill_tracker = None
    if bill_tracker is not None:
        bill_tracker.start()
    executions: dict[str, Any] = {}
    try:
        if tracker is not None:
            with tracker:
                measured = loss_gradient(model, x, y)
            executions = {
                k: int(v) for k, v in tracker.totals.items()
                if k in ("executions", "shots", "batches") and isinstance(v, (int, float))
            }
        else:
            measured = loss_gradient(model, x, y)
    except BaseException:
        n_recorded = len(receipt.manifest.get("task_arns", [])) if receipt is not None else 0
        if n_recorded:
            print(
                f"\nThe run stopped before its record was written. {n_recorded} task(s) had "
                f"already been created; they still run and are still billed.\n"
                f"They are listed in {receipt.path}\n"
                f'See their state with: braket-ledger pending "{receipt.path}"'
            )
        raise
    finally:
        if bill_tracker is not None:
            bill_tracker.stop()

    billing: dict[str, Any] = {}
    task_timing: dict[str, Any] = {}
    if bill_tracker is not None:
        billing = _braket_billing(
            bill_tracker, estimate["cost_usd"], estimate["aws_tasks"], estimate["upper_bound_usd"]
        )
        task_timing = bill_tracker.timeline.summary()
        aws_tasks = sum(
            sum((st.get("tasks") or {}).values())
            for st in (billing.get("quantum_tasks_statistics") or {}).values()
        )
        if billing.get("billed_cost_usd") is not None:
            print(
                f"Billed   : ${billing['billed_cost_usd']:.4f} vs estimated "
                f"${estimate['cost_usd']:.4f} in {aws_tasks} task(s)"
            )
        if billing.get("quantum_tasks_statistics") and aws_tasks != estimate["aws_tasks"]:
            print(
                f"WARNING: estimated {estimate['aws_tasks']} Braket task(s) but the SDK tracker "
                f"counted {aws_tasks}. The cost estimate was built on the wrong task count."
            )
        if task_timing.get("span_s") is not None:
            print(f"Timing   : first task created to last ended {task_timing['span_s']:.1f} s")
    if receipt is not None:
        print(f"Receipt  : {len(receipt.manifest.get('task_arns', []))} task(s) recorded in {receipt.path}")
        if bill_tracker is not None and bill_tracker.receipt_errors:
            print(f"WARNING: the receipt could not be kept up to date ({'; '.join(bill_tracker.receipt_errors)}).")

    comparison = compare(measured["gradient"], analytic["gradient"])
    q = comparison["groups"]["quantum_weights"]
    print(
        f"Device   : loss {measured['loss']:.4f}; cosine with analytic {comparison['cosine']:.3f} "
        f"over {comparison['n_entries']} entries (circuit weights {q['cosine']:.3f}), "
        f"norm ratio {comparison['norm_ratio']:.3f}, signs of the "
        f"{comparison['n_large_entries']} largest entries "
        f"{comparison['sign_agreement_large_entries']:.3f}"
    )
    record: dict[str, Any] = {
        "kind": GRADIENT_KIND,
        "record_version": GRADIENT_RECORD_VERSION,
        "qmlsurvey_version": __version__,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "backend": backend,
        "backend_kind": info.kind,
        "task": task,
        "seed": seed,
        "n_qubits": n_qubits,
        "n_layers": n_layers,
        "shots": shots,
        "noise_model": noise,
        "weights": weights,
        "reference_training_epochs": epochs if weights == "trained" else 0,
        "init_params_sha256": init_hash,
        "weights_sha256": weights_hash,
        "input_index": input_index,
        "input": [float(v) for v in x.reshape(-1)],
        "label": int(y[0]),
        "parameters": {name: int(p.numel()) for name, p in reference.named_parameters()},
        "circuits": {"forward": forward, "backward": backward, "total": forward + backward},
        "analytic": {"backend": REFERENCE_BACKEND, **analytic},
        "device": measured,
        "comparison_with_analytic": comparison,
        "shot_noise_reference": reference_block,
        "device_executions": executions,
        "estimate": estimate,
        "billing": billing,
        "task_timing": task_timing,
        "device_snapshot": snapshot,
        "notes": notes,
        "experiment_group": experiment_group,
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "packages": _collect_package_versions(),
        },
        "git": git_info,
        "hardware": _hardware_info(),
    }
    target = Path(out_dir or RESULTS_DIR)
    target.mkdir(parents=True, exist_ok=True)
    stem = record["timestamp_utc"].replace(":", "-")
    path = target / f"{stem}_{backend}_{task}.gradient.json"
    path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    record["_path"] = str(path)
    return record


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--backend", required=True, help="Backend name; see catalog.CATALOG.")
    p.add_argument("--task", required=True, choices=sorted(TASKS))
    p.add_argument("--shots", type=int, default=None)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--n-qubits", type=int, default=4)
    p.add_argument("--n-layers", type=int, default=2)
    p.add_argument(
        "--weights", choices=("initial", "trained"), default="initial",
        help="Take the gradient at the seeded initial weights (the first training step) or "
        "after training on analytic default.qubit.",
    )
    p.add_argument("--epochs", type=int, default=30, help="Training epochs for --weights trained.")
    p.add_argument("--lr", type=float, default=0.05)
    p.add_argument("--input-index", type=int, default=0, help="Which training input to use.")
    p.add_argument(
        "--repeats", type=int, default=20,
        help="Gradients taken on default.qubit at the same shots, for the shot-noise reference.",
    )
    p.add_argument("--max-cost-usd", type=float, default=0.0)
    p.add_argument("--yes", action="store_true", help="Skip interactive confirmation.")
    p.add_argument("--notes", default="")
    p.add_argument("--experiment-group", default="")
    for flag, key, what in (
        ("--noise-1q", "depolarizing_1q", "depolarizing probability after every one-qubit gate"),
        ("--noise-2q", "depolarizing_2q", "two-qubit depolarizing probability after every two-qubit gate"),
    ):
        p.add_argument(
            flag, dest=key, type=float, default=None,
            help=f"Inject noise: {what}. Density-matrix simulators only (dm1, braket.local.qubit).",
        )
    p.add_argument("--out-dir", type=Path, default=None, help="Override output dir (default: results/).")
    p.add_argument(
        "--manifest-dir", type=Path, default=None,
        help="Where a cloud run writes its task receipt (see the runner's --manifest-dir).",
    )
    args = p.parse_args()
    run_gradient(
        backend=args.backend, task=args.task, shots=args.shots, seed=args.seed,
        n_qubits=args.n_qubits, n_layers=args.n_layers, weights=args.weights,
        epochs=args.epochs, lr=args.lr, input_index=args.input_index, repeats=args.repeats,
        max_cost_usd=args.max_cost_usd, assume_yes=args.yes, notes=args.notes,
        experiment_group=args.experiment_group, out_dir=args.out_dir,
        manifest_dir=args.manifest_dir,
        noise={"depolarizing_1q": args.depolarizing_1q, "depolarizing_2q": args.depolarizing_2q},
    )


if __name__ == "__main__":
    main()
