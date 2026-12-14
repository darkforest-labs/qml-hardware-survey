"""Phase-1 cross-simulator matrix sweep.

Runs the Phase-0 reference config across every available local simulator and
every task. Free, local-only, no shots cap on default.qubit / lightning.qubit
(analytic), 1000 shots on braket.local.qubit (analytic mode unsupported).

Output: one JSON per (backend, task) under `results/phase1/cross_sim/`.

`--backends` / `--tasks` restrict the sweep, e.g. to fill in one backend
without repeating the others:

    python scripts/run_phase1_matrix.py --backends braket.local.qubit

The braket.local.qubit cells train by parameter-shift at finite shots, one
circuit execution per input and shifted parameter: 356,572 executions for
parity, about two hours on one core. The analytic cells take seconds.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from qmlsurvey.runner import run
from qmlsurvey.tasks import TASKS

REFERENCE_BASE = dict(
    epochs=30,
    lr=0.05,
    n_qubits=4,
    n_layers=2,
    seed=0,
    assume_yes=True,
    experiment_group="phase1-cross-sim",
)

# (backend, shots) — analytic where supported, 1000 for braket.local.qubit.
BACKENDS: list[tuple[str, int | None]] = [
    ("default.qubit", None),
    ("lightning.qubit", None),
    ("braket.local.qubit", 1000),
]

TASKS_TO_RUN = ("parity", "moons", "mnist_pca")

OUT_DIR = Path(__file__).resolve().parents[1] / "results" / "phase1" / "cross_sim"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--backends", nargs="+", choices=[b for b, _ in BACKENDS], default=None)
    p.add_argument("--tasks", nargs="+", choices=TASKS_TO_RUN, default=None)
    args = p.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for backend, shots in BACKENDS:
        if args.backends and backend not in args.backends:
            continue
        for task in TASKS_TO_RUN:
            if args.tasks and task not in args.tasks:
                continue
            if task not in TASKS:
                print(f"skip {backend}/{task}: task not available")
                continue
            print(f"\n=== {backend} / {task} (shots={shots}) ===")
            try:
                run(
                    backend=backend,
                    task=task,
                    shots=shots,
                    notes=f"Phase-1 cross-sim sweep on {backend}.",
                    out_dir=OUT_DIR,
                    **REFERENCE_BASE,
                )
            except Exception as exc:  # noqa: BLE001 — keep going across the matrix.
                print(f"skip {backend}/{task}: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
