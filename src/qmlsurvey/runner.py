"""
Runner: train the hybrid model on (backend, task), train a parameter-matched
classical baseline on the same data, and write a RunRecord JSON to results/.

With --forward-only the hybrid model is trained on analytic default.qubit
(free) and `backend` only evaluates the test split with those weights: one
circuit per test input, no gradients. That is the affordable way onto a paid
device, and it separates circuit fidelity from training under noise.

Hard guards:
- QPU and cloud-sim runs require --max-cost-usd; estimated cost must fit and
  the user must type 'yes' interactively (skipped when --yes is passed).
- QPU and cloud-sim runs keep a receipt: a braket-ledger manifest, outside the
  repository, that lists each task the moment it is created. If the process
  dies while a task waits in a queue, the task is still found and fetched.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as importlib_metadata
import json
import os
import platform
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import math
from typing import Any

import pennylane as qml
import torch
from torch import nn

from . import RUNRECORD_SCHEMA_VERSION, __version__, max_workers
from .backends import describe, device_snapshot, get_device, plugin_bundles_program_sets
from .baselines import MatchedMLP
from .catalog import estimate_cost_usd, estimate_task_count
from .model import HybridModel
from .tasks import TASKS
from .timing import timed_braket_tracker

REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "results"
# Receipts for paid tasks hold task ARNs, and a task ARN contains the AWS
# account id. They are written outside the repository, so they cannot be
# committed and `git clean` cannot delete them.
MANIFEST_DIR_ENV = "QMLSURVEY_MANIFEST_DIR"


def default_manifest_dir() -> Path:
    return Path(os.environ.get(MANIFEST_DIR_ENV) or Path.home() / ".qmlsurvey" / "manifests")
# Where --forward-only trains the weights: analytic, free, and the backend the
# Phase-0 reference records were made on.
REFERENCE_BACKEND = "default.qubit"


@dataclass
class TrainStats:
    # final_train_acc and final_loss are None in the `quantum` block of a
    # forward_only record: the device never saw the training split.
    final_train_acc: float | None
    final_test_acc: float
    best_test_acc: float
    final_loss: float | None
    epochs: int
    wall_time_s: float
    # Time the Braket tasks waited before RUNNING, and spent RUNNING, summed
    # over tasks (see RunRecord.task_timing). 0.0 on a local simulator. On a
    # cloud device from schema v7: measured, or None when the RUNNING state
    # was not observed for every task. Before v7 a cloud record holds 0.0
    # that means "not measured".
    queue_wait_s: float | None = 0.0
    device_runtime_s: float | None = 0.0
    # v2: per-epoch trace. Each entry:
    #   {epoch, loss, train_acc, test_acc, grad_l2, param_l2, wall_s}
    # Empty list on v1 records and on legacy callers.
    epoch_trace: list[dict[str, float]] = field(default_factory=list)


_TRACKED_PACKAGES = (
    "pennylane",
    "pennylane-lightning",
    "torch",
    "numpy",
    "scikit-learn",
    "amazon-braket-sdk",
    "amazon-braket-pennylane-plugin",
)


def _collect_package_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for pkg in _TRACKED_PACKAGES:
        try:
            versions[pkg] = importlib_metadata.version(pkg)
        except importlib_metadata.PackageNotFoundError:
            versions[pkg] = "not-installed"
    return versions


@dataclass
class RunRecord:
    schema_version: int
    qmlsurvey_version: str
    timestamp_utc: str
    backend: str
    backend_kind: str
    task: str
    n_qubits: int
    n_layers: int
    shots: int | None
    epochs: int
    learning_rate: float
    seed: int
    estimated_cost_usd: float
    quantum: TrainStats
    classical_baseline: TrainStats
    quantum_total_params: int
    classical_total_params: int
    experiment_group: str = ""
    notes: str = ""
    environment: dict[str, Any] = field(default_factory=dict)
    # v2 additive blocks. All default to empty so a legacy caller still works.
    git: dict[str, Any] = field(default_factory=dict)
    hardware: dict[str, Any] = field(default_factory=dict)
    circuit_fingerprint: dict[str, Any] = field(default_factory=dict)
    init_params_sha256: dict[str, str] = field(default_factory=dict)
    # predictions["quantum"] / ["classical"] = {y_true, y_pred, logits}
    predictions: dict[str, dict[str, Any]] = field(default_factory=dict)
    # billing populated only when backend_kind in {cloud_sim, qpu}; otherwise {}.
    billing: dict[str, Any] = field(default_factory=dict)
    # v3 additive blocks.
    # estimated_tasks: catalog.estimate_task_count for this run (what the cost
    # estimate was based on). broadcast_expanded: True when the model split the
    # batch per input (finite-shot devices; see model.py).
    estimated_tasks: int = 0
    broadcast_expanded: bool = False
    # Actual split sizes used (after any --n-train-subset / --n-test-subset).
    n_train: int = 0
    n_test: int = 0
    # device_snapshot: backends.device_snapshot taken *before* submission
    # (status, is_available, queue depth, execution windows). {} for local sims.
    device_snapshot: dict[str, Any] = field(default_factory=dict)
    # device_executions: qml.Tracker totals over the quantum model's training +
    # predictions ({executions, shots, ...}). Compare with estimated_tasks.
    device_executions: dict[str, Any] = field(default_factory=dict)
    # v4 additive blocks.
    # run_mode: "train" (train on `backend`) or "forward_only" (train on
    # REFERENCE_BACKEND, evaluate the test split on `backend`). In forward_only
    # mode `quantum` and predictions["quantum"] are what `backend` returned,
    # and `epochs` is the number of reference-training epochs.
    run_mode: str = "train"
    # forward_only: {trained_on, training (TrainStats of the reference run),
    # n_inputs, device_wall_s, device_expvals, reference_expvals (analytic, same
    # weights), expval_abs_diff_max / _mean, shot_noise_sigma_max,
    # reference_test_acc, prediction_agreement}. {} in train mode.
    forward_only: dict[str, Any] = field(default_factory=dict)
    # v7 additive. task_timing: when the Braket SDK reported each task as
    # created, RUNNING and ended (timing.TaskTimeline.summary); {} on a local
    # simulator. quantum.queue_wait_s and device_runtime_s are taken from it.
    task_timing: dict[str, Any] = field(default_factory=dict)
    # v6: device_snapshot may hold program_set limits; billing may hold
    # estimated_aws_tasks and estimated_cost_upper_bound_usd; see __init__.py.
    # v5 additive. noise_model: probabilities injected through
    # backends.get_device(noise=...) ({depolarizing_1q, depolarizing_2q});
    # {} when the device ran as it is. forward_only also gains
    # expval_diff_over_sigma_rms / _max (finite-shot runs only).
    noise_model: dict[str, float] = field(default_factory=dict)

    def write(self, out_dir: Path = RESULTS_DIR) -> Path:
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = f"{self.timestamp_utc.replace(':', '-')}_{self.backend}_{self.task}"
        path = out_dir / f"{stem}.json"
        path.write_text(json.dumps(asdict(self), indent=2))
        return path


def _param_l2(model: nn.Module) -> float:
    s = 0.0
    for p in model.parameters():
        s += float(p.detach().pow(2).sum().item())
    return s ** 0.5


def _grad_l2(model: nn.Module) -> float:
    s = 0.0
    for p in model.parameters():
        if p.grad is not None:
            s += float(p.grad.detach().pow(2).sum().item())
    return s ** 0.5


def _param_sha256(model: nn.Module) -> str:
    h = hashlib.sha256()
    for name, p in sorted(model.state_dict().items()):
        h.update(name.encode("utf-8"))
        # Cast to float32 bytes for stable hashing across float64/float32 inits.
        h.update(p.detach().cpu().to(torch.float32).contiguous().numpy().tobytes())
    return h.hexdigest()


def _git_info() -> dict[str, Any]:
    """Best-effort git SHA + dirty flag. Returns {} if git is unavailable."""
    repo = REPO_ROOT
    try:
        sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, stderr=subprocess.DEVNULL
        ).decode().strip()
        status = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=repo, stderr=subprocess.DEVNULL
        ).decode()
        return {"sha": sha, "dirty": bool(status.strip())}
    except (OSError, subprocess.CalledProcessError):
        return {}


def _hardware_info() -> dict[str, Any]:
    return {
        "machine": platform.machine(),
        "processor": platform.processor() or "unknown",
        "cpu_count": os.cpu_count(),
        # v4: the worker cap in force (see qmlsurvey.max_workers). Wall times
        # are only comparable between records that agree on these.
        "max_workers": max_workers(),
        "torch_threads": torch.get_num_threads(),
        "torch_cuda_available": bool(torch.cuda.is_available()),
        "torch_cuda_device": (
            torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
        ),
    }


def _circuit_fingerprint(qmodel: HybridModel, sample_input: torch.Tensor) -> dict[str, Any]:
    """Capture gate counts + depth via qml.specs. Returns {} on failure."""
    try:
        specs_fn = qml.specs(qmodel._qnode)
        specs = specs_fn(sample_input, qmodel.quantum_weights)
        # The shape of `specs` varies across PennyLane releases: a dict with a
        # "resources" entry (<=0.42) or a CircuitSpecs dataclass whose
        # `.resources` exposes gate_counts/depth/num_gates (>=0.43). Be defensive.
        resources = (
            specs.get("resources") if isinstance(specs, dict)
            else getattr(specs, "resources", None)
        )
        if resources is not None:
            gate_types = (
                getattr(resources, "gate_counts", None)
                or getattr(resources, "gate_types", None)
                or {}
            )
            depth = int(getattr(resources, "depth", 0) or 0)
            num_gates = int(getattr(resources, "num_gates", 0) or 0)
            num_wires = int(
                getattr(resources, "num_wires", None)
                or getattr(specs, "num_device_wires", None)
                or qmodel.n_qubits
            )
        else:
            gate_types = specs.get("gate_types", {}) if isinstance(specs, dict) else {}
            depth = int(specs.get("depth", 0)) if isinstance(specs, dict) else 0
            num_gates = sum(int(v) for v in gate_types.values())
            num_wires = qmodel.n_qubits
        return {
            "gate_counts": {str(k): int(v) for k, v in gate_types.items()},
            "depth": depth,
            "num_gates": num_gates,
            "num_wires": num_wires,
            "n_circuit_params": int(qmodel.quantum_weights.numel()),
            "interface": "torch",
            "diff_method": "best",
            "broadcast_expanded": bool(qmodel.broadcast_expanded),
        }
    except Exception as e:  # noqa: BLE001 — fingerprint is best-effort.
        return {"error": f"{type(e).__name__}: {e}"}


def _predictions_block(model: nn.Module, X: torch.Tensor, y: torch.Tensor) -> dict[str, Any]:
    model.eval()
    with torch.no_grad():
        logits = model(X)
        y_pred = logits.argmax(-1)
    return {
        "y_true": y.detach().cpu().tolist(),
        "y_pred": y_pred.detach().cpu().tolist(),
        "logits": logits.detach().cpu().to(torch.float32).tolist(),
    }


def _train(
    model: nn.Module,
    Xtr: torch.Tensor,
    ytr: torch.Tensor,
    Xte: torch.Tensor,
    yte: torch.Tensor,
    epochs: int,
    lr: float,
) -> TrainStats:
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss()
    best_test = 0.0
    final_loss = float("nan")
    trace: list[dict[str, float]] = []
    t0 = time.perf_counter()
    for epoch in range(epochs):
        epoch_t0 = time.perf_counter()
        model.train()
        opt.zero_grad()
        logits = model(Xtr)
        loss = loss_fn(logits, ytr)
        loss.backward()
        grad_l2 = _grad_l2(model)
        opt.step()
        param_l2 = _param_l2(model)
        final_loss = float(loss.item())

        model.eval()
        with torch.no_grad():
            train_acc = (model(Xtr).argmax(-1) == ytr).float().mean().item()
            test_acc = (model(Xte).argmax(-1) == yte).float().mean().item()
            best_test = max(best_test, test_acc)
        trace.append(
            {
                "epoch": epoch,
                "loss": final_loss,
                "train_acc": float(train_acc),
                "test_acc": float(test_acc),
                "grad_l2": grad_l2,
                "param_l2": param_l2,
                "wall_s": time.perf_counter() - epoch_t0,
            }
        )
    wall = time.perf_counter() - t0

    final_train_acc = trace[-1]["train_acc"] if trace else 0.0
    final_test_acc = trace[-1]["test_acc"] if trace else 0.0
    return TrainStats(
        final_train_acc=float(final_train_acc),
        final_test_acc=float(final_test_acc),
        best_test_acc=float(best_test),
        final_loss=final_loss,
        epochs=epochs,
        wall_time_s=wall,
        epoch_trace=trace,
    )


def _forward_compare(
    qmodel: HybridModel,
    ref_model: HybridModel,
    X: torch.Tensor,
    y: torch.Tensor,
    shots: int | None,
) -> tuple[TrainStats, dict[str, Any], dict[str, Any], dict[str, Any]]:
    """One forward pass over `X` on the target device, compared input by input
    with the analytic reference model holding the same weights.

    Returns the device's TrainStats, its predictions block, the reference's
    predictions block, and the comparison fields of the forward_only block.
    """
    qmodel.eval()
    ref_model.eval()
    t0 = time.perf_counter()
    with torch.no_grad():
        dev_z = qmodel.expvals(X)
        dev_logits = qmodel.decoder(dev_z)
    wall = time.perf_counter() - t0
    with torch.no_grad():
        ref_z = ref_model.expvals(X)
        ref_logits = ref_model.decoder(ref_z)
    dev_pred, ref_pred = dev_logits.argmax(-1), ref_logits.argmax(-1)
    dev_acc = float((dev_pred == y).float().mean().item())
    diff = (dev_z - ref_z).abs()

    def _preds(pred: torch.Tensor, logits: torch.Tensor) -> dict[str, Any]:
        return {
            "y_true": y.detach().cpu().tolist(),
            "y_pred": pred.detach().cpu().tolist(),
            "logits": logits.detach().cpu().to(torch.float32).tolist(),
        }

    stats = TrainStats(
        final_train_acc=None,
        final_test_acc=dev_acc,
        best_test_acc=dev_acc,
        final_loss=None,
        epochs=0,
        wall_time_s=wall,
    )
    comparison = {
        "n_inputs": int(len(X)),
        "device_wall_s": wall,
        "device_expvals": dev_z.detach().cpu().to(torch.float32).tolist(),
        "reference_expvals": ref_z.detach().cpu().to(torch.float32).tolist(),
        "expval_abs_diff_max": float(diff.max().item()),
        "expval_abs_diff_mean": float(diff.mean().item()),
        # One <Z> estimated from `shots` samples has standard deviation
        # sqrt((1 - <Z>^2) / shots), so at most 1 / sqrt(shots). Differences
        # well beyond a few of these are not shot noise.
        "shot_noise_sigma_max": (1.0 / shots**0.5) if shots else 0.0,
        "reference_test_acc": float((ref_pred == y).float().mean().item()),
        "prediction_agreement": float((dev_pred == ref_pred).float().mean().item()),
    }
    if shots:
        # Each difference in units of that value's own shot-noise sigma. Pure
        # sampling error gives an RMS near 1; a noisy device sits above it.
        # The variance is floored at one count so an analytic +-1 cannot
        # divide by zero.
        sigma = ((1.0 - ref_z**2).clamp(min=1.0 / shots) / shots).sqrt()
        z = (dev_z - ref_z) / sigma
        comparison["expval_diff_over_sigma_rms"] = float(z.pow(2).mean().sqrt().item())
        comparison["expval_diff_over_sigma_max"] = float(z.abs().max().item())
    return stats, _preds(dev_pred, dev_logits), _preds(ref_pred, ref_logits), comparison


def _program_set_executables(
    kind: str, snapshot: dict[str, Any], forward_only: bool, n_circuits: int, shots: int | None
) -> int | None:
    """The device's program-set size, if this run goes out as ONE program set.

    Only a forward-only QPU run qualifies: it submits a single batch, one
    circuit per test input. That batch must fit the device's limits on
    executables and total shots. Anything else (training, or a batch that
    would need several program sets) keeps the one-fee-per-circuit upper
    bound, because how the plugin splits it is not something this project has
    seen billed.
    """
    if kind != "qpu" or not forward_only or not shots:
        return None
    limits = (snapshot or {}).get("program_set") or {}
    max_executables, max_total_shots = limits.get("max_executables"), limits.get("max_total_shots")
    if not max_executables or n_circuits > max_executables:
        return None
    if max_total_shots and n_circuits * shots > max_total_shots:
        return None
    return int(max_executables)


def _braket_billing(
    tracker, est_cost: float, est_aws_tasks: int | None = None, est_upper_bound: float | None = None
) -> dict[str, Any]:
    """Serialise a braket.tracking.Tracker into the RunRecord billing block."""
    out: dict[str, Any] = {"estimated_cost_usd": float(est_cost)}
    if est_aws_tasks is not None:
        out["estimated_aws_tasks"] = int(est_aws_tasks)
    if est_upper_bound is not None:
        out["estimated_cost_upper_bound_usd"] = float(est_upper_bound)
    try:
        stats = tracker.quantum_tasks_statistics()
        per_device: dict[str, Any] = {}
        for arn, st in stats.items():
            row: dict[str, Any] = {}
            for k, v in st.items():
                if hasattr(v, "total_seconds"):
                    row[f"{k}_s"] = float(v.total_seconds())
                elif isinstance(v, dict):
                    row[k] = {str(kk): int(vv) for kk, vv in v.items()}
                else:
                    row[k] = v
            per_device[arn] = row
        out["quantum_tasks_statistics"] = per_device
        sim = tracker.simulator_tasks_cost()
        qpu = tracker.qpu_tasks_cost()
        out["simulator_tasks_cost_usd"] = float(sim)
        out["qpu_tasks_cost_usd"] = float(qpu)
        out["billed_cost_usd"] = float(sim + qpu)
        out["billed_over_estimated"] = (
            float(sim + qpu) / float(est_cost) if est_cost else None
        )
    except Exception as e:  # noqa: BLE001 — never lose the run over the bill.
        out["error"] = repr(e)
    return out


def _confirm_cost(
    backend: str,
    est_cost: float,
    max_cost: float,
    assume_yes: bool,
    n_tasks: int = 1,
    snapshot: dict[str, Any] | None = None,
    aws_tasks: int | None = None,
) -> None:
    info = describe(backend)
    if info.kind == "local_sim":
        return
    # aws_tasks differs from n_tasks only when the circuits go out as program sets.
    what = f"{n_tasks} tasks"
    if aws_tasks is not None and aws_tasks != n_tasks:
        what = f"{n_tasks} circuits in {aws_tasks} program-set task(s)"
    if est_cost > max_cost:
        sys.exit(
            f"Estimated cost ${est_cost:.4f} ({what}) exceeds --max-cost-usd "
            f"${max_cost:.4f}. Aborting. Reduce epochs / batch, not the cap."
        )
    if assume_yes:
        return
    snap = snapshot or {}
    avail = snap.get("is_available")
    avail_s = "unknown" if avail is None else ("yes" if avail else "NO — will queue to next window")
    print(
        f"\nBackend       : {info.name} ({info.kind})\n"
        f"Device status : {snap.get('status', 'unknown')}, available now: {avail_s}\n"
        f"Queue depth   : {snap.get('queue_depth', 'unknown')}\n"
        f"Est. tasks    : {what}\n"
        f"Estimated cost: ${est_cost:.4f}\n"
        f"Cost cap      : ${max_cost:.4f}\n"
    )
    reply = input("Type 'yes' to submit, anything else to abort: ").strip().lower()
    if reply != "yes":
        sys.exit("Aborted by user.")


def _receipt_device(snapshot: dict[str, Any]) -> dict[str, Any]:
    """What the device said just before submission, for the receipt.

    braket-ledger's snapshot also keeps the calibration, and the calibration
    published at submission is the only copy of it there will ever be. It is a
    free read and never raises. If the device could not be read a moment ago
    it is not tried again.
    """
    if not snapshot.get("arn") or "error" in snapshot:
        return snapshot
    try:
        from braket_ledger import snapshot as ledger_snapshot

        return ledger_snapshot(snapshot["arn"])
    except Exception:  # noqa: BLE001 — the smaller snapshot is still a record.
        return snapshot


def _open_receipt(manifest_dir: Path, stem: str, body: dict[str, Any]) -> Any:
    """Start the receipt for a paid run: a braket-ledger manifest, written now.

    Called after the cost check and just before the first task can be created,
    with a path no earlier run has used. If the file cannot be started the run
    stops here, where nothing has been spent.
    """
    try:
        from braket_ledger import open_manifest
    except ImportError:
        sys.exit(
            "braket-ledger is not installed, so this paid run would keep no receipt of its "
            "tasks. Nothing was submitted. Install it with: pip install -e .[braket]"
        )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = Path(manifest_dir) / f"{stem}_{stamp}_{uuid.uuid4().hex[:6]}.manifest.json"
    try:
        return open_manifest(body, path)
    except Exception as exc:  # noqa: BLE001 — any failure here is before the first task.
        sys.exit(f"Could not start the receipt {path}: {exc!r}. Nothing was submitted.")


def run(
    backend: str,
    task: str,
    epochs: int = 30,
    lr: float = 0.05,
    n_qubits: int = 4,
    n_layers: int = 2,
    shots: int | None = None,
    seed: int = 0,
    max_cost_usd: float = 0.0,
    assume_yes: bool = False,
    notes: str = "",
    experiment_group: str = "",
    out_dir: Path | None = None,
    n_train_subset: int | None = None,
    n_test_subset: int | None = None,
    forward_only: bool = False,
    noise: dict[str, float] | None = None,
    manifest_dir: Path | None = None,
) -> RunRecord:
    if task not in TASKS:
        raise SystemExit(f"Unknown task {task!r}. Available: {sorted(TASKS)}")
    # Captured now, not when the record is written: a QPU task can sit in a
    # queue for hours, and the record must name the code that was submitted.
    git_info = _git_info()
    torch.manual_seed(seed)

    Xtr, ytr, Xte, yte, meta = TASKS[task].load(seed=seed)
    # Optional micro-batch: keep the first k samples of each split. The task
    # loaders are seeded, so this is deterministic. Exists so that a paid
    # cloud/QPU run can be made small enough to afford (see README "Cost
    # reality"); it changes the experiment, and the record says so.
    if n_train_subset is not None:
        Xtr, ytr = Xtr[:n_train_subset], ytr[:n_train_subset]
    if n_test_subset is not None:
        Xte, yte = Xte[:n_test_subset], yte[:n_test_subset]
    n_train, n_test = int(len(Xtr)), int(len(Xte))

    info = describe(backend)
    # Forward-only submits one circuit per test input and nothing else, which
    # is what the training formula gives for zero epochs.
    n_tasks = estimate_task_count(
        n_train=n_train,
        n_test=n_test,
        n_qubits=n_qubits,
        n_layers=n_layers,
        epochs=0 if forward_only else epochs,
    )
    snapshot = device_snapshot(backend)  # {} for local sims; free otherwise.
    # A forward-only QPU batch that fits in one program set is priced as one
    # task; everything else as one task per circuit (see catalog.estimate_cost_usd).
    ps_executables = _program_set_executables(info.kind, snapshot, forward_only, n_tasks, shots)
    est_upper_bound = estimate_cost_usd(backend, shots or 0, n_tasks=n_tasks)
    est_cost = estimate_cost_usd(
        backend, shots or 0, n_tasks=n_tasks, program_set_executables=ps_executables
    )
    est_aws_tasks = math.ceil(n_tasks / ps_executables) if ps_executables else n_tasks
    if ps_executables:
        print(
            f"Cost estimate: ${est_cost:.4f} for {n_tasks} circuits in {est_aws_tasks} program-set "
            f"task(s); ${est_upper_bound:.4f} if they were sent as separate tasks."
        )
    _confirm_cost(
        backend, est_cost, max_cost_usd, assume_yes,
        n_tasks=n_tasks, snapshot=snapshot, aws_tasks=est_aws_tasks,
    )

    model_kwargs = dict(
        in_features=meta["in_features"],
        out_features=meta["out_features"],
        n_qubits=n_qubits,
        n_layers=n_layers,
    )
    ref_model = None
    ref_stats = None
    if forward_only:
        # Train where it is free. The reference model is created at the same
        # point of the seeded RNG stream as the model of a normal run, so its
        # initial weights (init_params_sha256) and training match a
        # REFERENCE_BACKEND run with the same seed and config.
        ref_model = HybridModel(
            device=get_device(REFERENCE_BACKEND, wires=n_qubits, shots=None), **model_kwargs
        )
        qinit_hash = _param_sha256(ref_model)
        ref_stats = _train(ref_model, Xtr, ytr, Xte, yte, epochs=epochs, lr=lr)
        print(
            f"Reference: trained on {REFERENCE_BACKEND} (analytic), "
            f"test={ref_stats.final_test_acc:.3f} time={ref_stats.wall_time_s:.2f}s"
        )
    noise = {k: float(v) for k, v in (noise or {}).items() if v}
    device = get_device(backend, wires=n_qubits, shots=shots, noise=noise or None)
    if noise:
        print(f"Injected noise: {noise}")
    if ps_executables and not plugin_bundles_program_sets(device):
        # Creating the device submits nothing, so stopping here costs nothing.
        sys.exit(
            f"The estimate (${est_cost:.4f}) assumes one program-set task, but the installed "
            "Braket plugin will not bundle this batch, which would cost "
            f"${est_upper_bound:.4f}. Nothing was submitted."
        )
    if forward_only:
        # The target model's own random init is thrown away, so it must not
        # advance the RNG stream the classical baseline is initialised from.
        with torch.random.fork_rng():
            qmodel = HybridModel(device=device, **model_kwargs)
        qmodel.load_state_dict(ref_model.state_dict())
    else:
        qmodel = HybridModel(device=device, **model_kwargs)
        qinit_hash = _param_sha256(qmodel)
    print(
        f"Quantum model parameters: {qmodel.n_total_params} "
        f"(broadcast_expanded={qmodel.broadcast_expanded}, est. device tasks={n_tasks})"
    )
    fingerprint = _circuit_fingerprint(qmodel, Xtr[:1])
    try:
        tracker = qml.Tracker(device)
    except Exception:  # noqa: BLE001 — tracking is best-effort.
        tracker = None
    # On Braket cloud devices also capture what AWS will actually bill, and
    # keep a receipt: the tasks are paid for whether or not this process lives
    # to write its record, and a QPU task can wait for hours.
    bill_tracker = None
    receipt = None
    if info.kind in ("cloud_sim", "qpu"):
        run_mode = "forward_only" if forward_only else "train"
        receipt = _open_receipt(
            manifest_dir or default_manifest_dir(),
            f"{backend}_{task}_{run_mode}",
            {
                "experiment": experiment_group or f"{task} on {backend}",
                "written_by": f"qmlsurvey {__version__} runner",
                "run": {
                    "backend": backend,
                    "backend_kind": info.kind,
                    "task": task,
                    "run_mode": run_mode,
                    "seed": seed,
                    "epochs": epochs,
                    "lr": lr,
                    "n_qubits": n_qubits,
                    "n_layers": n_layers,
                    "shots": shots,
                    "n_train": n_train,
                    "n_test": n_test,
                    "n_train_subset": n_train_subset,
                    "n_test_subset": n_test_subset,
                    "noise": noise,
                    "notes": notes,
                    "quantum_init_params_sha256": qinit_hash,
                    "circuit_fingerprint": fingerprint,
                    "record_dir": str(out_dir or RESULTS_DIR),
                },
                "git": git_info,
                "estimate": {
                    "cost_usd": est_cost,
                    "max_cost_usd": max_cost_usd,
                    "circuits": n_tasks,
                    "aws_tasks": est_aws_tasks,
                },
                "device": _receipt_device(snapshot),
            },
        )
        print(f"Receipt  : {receipt.path} (lists each task as it is created)")
        label = (
            f"forward pass over the test split: {n_test} inputs x {shots} shots"
            if forward_only
            else f"training run: {epochs} epoch(s), {n_train} train / {n_test} test inputs"
        )
        try:
            bill_tracker = timed_braket_tracker(receipt=receipt, label=label)
        except Exception:  # noqa: BLE001 — optional dependency.
            bill_tracker = None
    if bill_tracker is not None:
        bill_tracker.start()
    ref_preds: dict[str, Any] = {}
    fwd_block: dict[str, Any] = {}

    def _execute() -> tuple[TrainStats, dict[str, Any]]:
        nonlocal ref_preds, fwd_block
        if forward_only:
            stats, preds, ref_preds, fwd_block = _forward_compare(
                qmodel, ref_model, Xte, yte, shots
            )
            return stats, preds
        return (
            _train(qmodel, Xtr, ytr, Xte, yte, epochs=epochs, lr=lr),
            _predictions_block(qmodel, Xte, yte),
        )

    try:
        if tracker is not None:
            with tracker:
                qstats, qpreds = _execute()
            executions = {
                k: (int(v) if isinstance(v, (int, float)) else v)
                for k, v in tracker.totals.items()
                if k in ("executions", "shots", "batches", "simulations")
            }
        else:
            qstats, qpreds = _execute()
            executions = {}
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
    billing = (
        _braket_billing(
            bill_tracker, est_cost, est_aws_tasks, est_upper_bound if ps_executables else None
        )
        if bill_tracker is not None
        else {}
    )
    if billing.get("billed_cost_usd") is not None:
        print(
            f"Billed   : ${billing['billed_cost_usd']:.4f} vs estimated ${est_cost:.4f} "
            f"(x{billing.get('billed_over_estimated') or 0:.2f})"
        )
    task_timing: dict[str, Any] = {}
    if bill_tracker is not None:
        task_timing = bill_tracker.timeline.summary()
        # On a cloud device an unobserved wait is unknown, not zero.
        qstats.queue_wait_s = (task_timing.get("created_to_running_s") or {}).get("sum")
        qstats.device_runtime_s = (task_timing.get("running_to_ended_s") or {}).get("sum")
        if task_timing.get("created_to_ended_s"):
            split = (
                f"waiting {qstats.queue_wait_s:.1f} s, running {qstats.device_runtime_s:.1f} s"
                if qstats.queue_wait_s is not None
                else "RUNNING state not seen for every task, so no split"
            )
            print(
                f"Timing   : {task_timing['n_ended']} task(s), first created to last ended "
                f"{task_timing['span_s']:.1f} s ({split}; "
                f"poll gap <= {task_timing['max_poll_gap_s']:.1f} s)"
            )
    aws_tasks = sum(
        sum((st.get("tasks") or {}).values())
        for st in (billing.get("quantum_tasks_statistics") or {}).values()
    )
    if receipt is not None:
        n_recorded = len(receipt.manifest.get("task_arns", []))
        print(f"Receipt  : {n_recorded} task(s) recorded in {receipt.path}")
        if bill_tracker is not None and bill_tracker.receipt_errors:
            print(
                "WARNING: the receipt could not be kept up to date "
                f"({'; '.join(bill_tracker.receipt_errors)})."
            )
        elif billing.get("quantum_tasks_statistics") and n_recorded != aws_tasks:
            print(
                f"WARNING: the receipt lists {n_recorded} task(s) but the SDK tracker counted "
                f"{aws_tasks}."
            )
    if billing.get("quantum_tasks_statistics") and aws_tasks != est_aws_tasks:
        print(
            f"WARNING: estimated {est_aws_tasks} Braket task(s) but the SDK tracker counted "
            f"{aws_tasks}. The cost estimate was built on the wrong task count."
        )
    print(
        f"Quantum  : test={qstats.final_test_acc:.3f} best={qstats.best_test_acc:.3f} "
        f"time={qstats.wall_time_s:.2f}s executions={executions.get('executions', '?')}"
    )
    if forward_only:
        fwd_block = {
            "trained_on": REFERENCE_BACKEND,
            "training": asdict(ref_stats),
            **fwd_block,
        }
        print(
            f"Forward  : {fwd_block['n_inputs']} inputs on {backend}; "
            f"max |dZ| vs analytic={fwd_block['expval_abs_diff_max']:.4f} "
            f"(shot-noise sigma <= {fwd_block['shot_noise_sigma_max']:.4f}), "
            f"prediction agreement={fwd_block['prediction_agreement']:.3f}"
            + (
                f", diff/sigma rms={fwd_block['expval_diff_over_sigma_rms']:.2f}"
                if "expval_diff_over_sigma_rms" in fwd_block
                else ""
            )
        )

    cmodel = MatchedMLP(meta["in_features"], meta["out_features"], qmodel.n_total_params)
    cinit_hash = _param_sha256(cmodel)
    cstats = _train(cmodel, Xtr, ytr, Xte, yte, epochs=epochs, lr=lr)
    print(
        f"Classical: test={cstats.final_test_acc:.3f} best={cstats.best_test_acc:.3f} "
        f"time={cstats.wall_time_s:.2f}s  (params={cmodel.n_total_params}, hidden={cmodel.hidden})"
    )
    cpreds = _predictions_block(cmodel, Xte, yte)

    # Fail loudly in the log if the estimator drifted from reality; a Braket
    # bill is the alternative. Analytic local sims legitimately execute far
    # fewer tapes (one broadcasted tape per call), so only check expanded runs.
    if qmodel.broadcast_expanded and executions.get("executions") not in (None, n_tasks):
        print(
            f"WARNING: estimated {n_tasks} device tasks but tracker counted "
            f"{executions['executions']}. Check catalog.estimate_task_count."
        )

    record = RunRecord(
        schema_version=RUNRECORD_SCHEMA_VERSION,
        qmlsurvey_version=__version__,
        timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        backend=backend,
        backend_kind=info.kind,
        task=task,
        n_qubits=n_qubits,
        n_layers=n_layers,
        shots=shots,
        epochs=epochs,
        learning_rate=lr,
        seed=seed,
        estimated_cost_usd=est_cost,
        quantum=qstats,
        classical_baseline=cstats,
        quantum_total_params=qmodel.n_total_params,
        classical_total_params=cmodel.n_total_params,
        experiment_group=experiment_group,
        notes=notes,
        environment={
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "packages": _collect_package_versions(),
        },
        git=git_info,
        hardware=_hardware_info(),
        circuit_fingerprint=fingerprint,
        init_params_sha256={"quantum": qinit_hash, "classical": cinit_hash},
        predictions={
            "quantum": qpreds,
            "classical": cpreds,
            **({"quantum_reference": ref_preds} if forward_only else {}),
        },
        billing=billing,
        estimated_tasks=n_tasks,
        broadcast_expanded=qmodel.broadcast_expanded,
        n_train=n_train,
        n_test=n_test,
        device_snapshot=snapshot,
        device_executions=executions,
        run_mode="forward_only" if forward_only else "train",
        forward_only=fwd_block,
        noise_model=noise,
        task_timing=task_timing,
    )
    out = record.write(out_dir=out_dir or RESULTS_DIR)
    try:
        print(f"Wrote {out.relative_to(REPO_ROOT)}")
    except ValueError:
        print(f"Wrote {out}")
    return record


def main() -> None:
    p = argparse.ArgumentParser(prog="qmlsurvey")
    p.add_argument("--backend", required=True, help="Backend name; see catalog.CATALOG.")
    p.add_argument("--task", required=True, choices=sorted(TASKS))
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--lr", type=float, default=0.05)
    p.add_argument("--n-qubits", type=int, default=4)
    p.add_argument("--n-layers", type=int, default=2)
    p.add_argument("--shots", type=int, default=None)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--max-cost-usd", type=float, default=0.0)
    p.add_argument("--yes", action="store_true", help="Skip interactive confirmation.")
    p.add_argument("--notes", default="")
    p.add_argument("--experiment-group", default="", help="Optional tag to group related runs.")
    p.add_argument(
        "--n-train-subset",
        type=int,
        default=None,
        help="Use only the first k training samples (micro-batch for paid runs).",
    )
    p.add_argument(
        "--n-test-subset",
        type=int,
        default=None,
        help="Use only the first k test samples (micro-batch for paid runs).",
    )
    p.add_argument(
        "--forward-only",
        action="store_true",
        help=(
            "Train on analytic default.qubit (free), then run only the test-split "
            "forward pass on --backend with those weights: one circuit per test input."
        ),
    )
    for flag, key, what in (
        ("--noise-1q", "depolarizing_1q", "depolarizing probability after every one-qubit gate"),
        ("--noise-2q", "depolarizing_2q", "two-qubit depolarizing probability after every two-qubit gate"),
    ):
        p.add_argument(
            flag,
            dest=key,
            type=float,
            default=None,
            help=f"Inject noise: {what}. Density-matrix simulators only (dm1, braket.local.qubit).",
        )
    p.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Override output dir (default: results/).",
    )
    p.add_argument(
        "--manifest-dir",
        type=Path,
        default=None,
        help=(
            "Where a cloud run writes the receipt listing its task ARNs "
            f"(default: ${MANIFEST_DIR_ENV}, else ~/.qmlsurvey/manifests). An ARN contains "
            "the AWS account id: keep this outside the repository."
        ),
    )
    args = p.parse_args()
    run(
        backend=args.backend,
        task=args.task,
        epochs=args.epochs,
        lr=args.lr,
        n_qubits=args.n_qubits,
        n_layers=args.n_layers,
        shots=args.shots,
        seed=args.seed,
        max_cost_usd=args.max_cost_usd,
        assume_yes=args.yes,
        notes=args.notes,
        experiment_group=args.experiment_group,
        out_dir=args.out_dir,
        manifest_dir=args.manifest_dir,
        n_train_subset=args.n_train_subset,
        n_test_subset=args.n_test_subset,
        forward_only=args.forward_only,
        noise={
            k: getattr(args, k)
            for k in ("depolarizing_1q", "depolarizing_2q")
            if getattr(args, k) is not None
        },
    )


if __name__ == "__main__":
    main()
