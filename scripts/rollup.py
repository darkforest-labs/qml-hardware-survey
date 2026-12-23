"""Roll up everything under ``results/`` into ``results/SUMMARY.md``.

Schema-aware: dispatches on ``experiment_group`` (with ``schema_version``
gating). Three groups are currently understood:

- ``phase1-cross-sim``    — one ``RunRecord`` per file (cross-sim matrix).
- ``phase1-shot-noise``   — one summary file with a ``cells`` list.
- ``phase1-trainability`` — one summary file with a ``cells`` list.
- ``phase2-*`` (any group starting with ``phase2``) — one ``RunRecord`` per
  file from a Braket cloud simulator or QPU; tabulated with estimated vs
  tracked tasks and estimated vs billed cost.

Anything else with a recognised ``schema_version`` but unknown group is
listed as "unrecognised" with its path and group, so new result kinds show
up rather than being silently dropped.

Pure-stdlib on purpose — keeps `qmlsurvey`'s footprint small.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
OUT_PATH = RESULTS_DIR / "SUMMARY.md"

SUPPORTED_SCHEMA = {1, 2, 3, 4, 5, 6, 7}


def _load_all() -> list[tuple[Path, dict]]:
    out: list[tuple[Path, dict]] = []
    for p in sorted(RESULTS_DIR.rglob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            out.append((p, data))
    return out


def _fmt(v: Any, kind: str = "g") -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        if kind == "acc":
            return f"{v:.4f}"
        if kind == "loss":
            return f"{v:.6f}"
        if kind == "wall":
            return f"{v:.2f}"
        if kind == "sci":
            return f"{v:.3e}"
        return f"{v:g}"
    return str(v)


def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    sep = ["---"] * len(headers)
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join(sep) + " |"]
    for r in rows:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out)


def _cross_sim_section(records: list[dict]) -> str:
    records_sorted = sorted(records, key=lambda r: (r.get("backend", ""), r.get("task", "")))
    headers = [
        "backend",
        "task",
        "n_qubits",
        "n_layers",
        "shots",
        "epochs",
        "q_test_acc",
        "q_loss",
        "q_wall_s",
        "cls_test_acc",
        "cls_wall_s",
    ]
    rows = []
    for r in records_sorted:
        q = r.get("quantum", {}) or {}
        c = r.get("classical_baseline", {}) or {}
        rows.append(
            [
                str(r.get("backend", "—")),
                str(r.get("task", "—")),
                _fmt(r.get("n_qubits")),
                _fmt(r.get("n_layers")),
                _fmt(r.get("shots")) if r.get("shots") is not None else "analytic",
                _fmt(r.get("epochs")),
                _fmt(q.get("final_test_acc"), "acc"),
                _fmt(q.get("final_loss"), "loss"),
                _fmt(q.get("wall_time_s"), "wall"),
                _fmt(c.get("final_test_acc"), "acc"),
                _fmt(c.get("wall_time_s"), "wall"),
            ]
        )
    return _md_table(headers, rows)


def _task_times(r: dict, details: dict[str, dict]) -> tuple[Any, Any, Any]:
    """(first created to last ended, waiting, running) in seconds for a paid run.

    From the record's task_timing block (schema v7 on). An older record has no
    timing of its own; if a task-details file was fetched for it, that file's
    created-to-ended time is used and the split stays empty.
    """
    timing = r.get("task_timing") or {}
    q = r.get("quantum", {}) or {}
    if timing:
        return timing.get("span_s"), q.get("queue_wait_s"), q.get("device_runtime_s")
    task = (details.get(r.get("_file", "")) or {}).get("task") or {}
    return task.get("created_to_ended_s"), None, None


def _cloud_section(records: list[dict], details: dict[str, dict] | None = None) -> str:
    """Paid runs: what we predicted vs what the device executed and AWS billed."""
    details = details or {}
    records_sorted = sorted(records, key=lambda r: r.get("timestamp_utc", ""))
    headers = [
        "timestamp_utc",
        "backend",
        "task",
        "mode",
        "n_train/n_test",
        "epochs",
        "shots",
        "noise",
        "est_tasks",
        "executed",
        "aws_tasks",
        "est_cost_usd",
        "billed_usd",
        "billed_s",
        "tasks_span_s",
        "waiting_s",
        "running_s",
        "q_test_acc",
        "dz_sigma_rms",
        "cls_test_acc",
        "avail_at_submit",
    ]
    rows = []
    for r in records_sorted:
        q = r.get("quantum", {}) or {}
        c = r.get("classical_baseline", {}) or {}
        b = r.get("billing", {}) or {}
        ex = r.get("device_executions", {}) or {}
        snap = r.get("device_snapshot", {}) or {}
        stats = b.get("quantum_tasks_statistics", {}) or {}
        billed_s = None
        aws_tasks = None
        for st in stats.values():
            # QPU tasks carry no billed duration; leave the cell empty for them.
            if "billed_execution_duration_s" in st:
                billed_s = (billed_s or 0.0) + float(st["billed_execution_duration_s"])
            aws_tasks = (aws_tasks or 0) + sum((st.get("tasks") or {}).values())
        noise = r.get("noise_model") or {}
        noise_s = ", ".join(f"{k.replace('depolarizing_', '')} {v:g}" for k, v in noise.items())
        fwd = r.get("forward_only") or {}
        span_s, waiting_s, running_s = _task_times(r, details)
        rows.append(
            [
                str(r.get("timestamp_utc", "—")),
                str(r.get("backend", "—")),
                str(r.get("task", "—")),
                str(r.get("run_mode", "train")),
                f"{r.get('n_train', '—')}/{r.get('n_test', '—')}",
                _fmt(r.get("epochs")),
                _fmt(r.get("shots")),
                noise_s or "—",
                _fmt(r.get("estimated_tasks")),
                _fmt(ex.get("executions")),
                _fmt(aws_tasks),
                _fmt(r.get("estimated_cost_usd"), "acc"),
                _fmt(b.get("billed_cost_usd"), "acc"),
                _fmt(billed_s, "wall"),
                _fmt(span_s, "wall"),
                _fmt(waiting_s, "wall"),
                _fmt(running_s, "wall"),
                _fmt(q.get("final_test_acc"), "acc"),
                _fmt(fwd.get("expval_diff_over_sigma_rms"), "wall"),
                _fmt(c.get("final_test_acc"), "acc"),
                str(snap.get("is_available", "—")),
            ]
        )
    return _md_table(headers, rows)


def _shot_noise_section(summary: dict) -> str:
    ref = summary.get("reference", {}) or {}
    head = (
        f"Reference: `{ref.get('backend')}` analytic, "
        f"final_test_acc={_fmt(ref.get('final_test_acc'), 'acc')}, "
        f"final_loss={_fmt(ref.get('final_loss'), 'loss')}, "
        f"n_trials={summary.get('n_trials')}.\n\n"
    )
    headers = ["backend", "shots", "acc_mean", "acc_std", "acc_min", "acc_max", "note"]
    rows = []
    for c in summary.get("cells", []):
        err = c.get("error")
        shots_s = _fmt(c.get("shots")) if c.get("shots") is not None else "analytic"
        if err:
            note = err.split("\n")[0][:80]
            rows.append(
                [str(c.get("backend", "—")), shots_s, "—", "—", "—", "—", note]
            )
        else:
            rows.append(
                [
                    str(c.get("backend", "—")),
                    shots_s,
                    _fmt(c.get("acc_mean"), "acc"),
                    _fmt(c.get("acc_std"), "acc"),
                    _fmt(c.get("acc_min"), "acc"),
                    _fmt(c.get("acc_max"), "acc"),
                    "",
                ]
            )
    return head + _md_table(headers, rows)


def _trainability_section(summary: dict) -> str:
    cells = summary.get("cells", [])
    if not cells:
        return "_(no cells)_"
    nq_set = sorted({c["n_qubits"] for c in cells})
    nl_set = sorted({c["n_layers"] for c in cells})
    by_cell = {(c["n_qubits"], c["n_layers"]): c for c in cells}
    head = (
        f"Backend: `{summary.get('backend')}`, "
        f"inits/cell={summary.get('n_inits_per_cell')}, "
        f"batch={summary.get('batch')}, "
        f"init={summary.get('init_distribution')}, "
        f"loss={summary.get('loss')}, "
        f"wall={_fmt(summary.get('wall_time_s_total'), 'wall')}s.\n\n"
        f"`grad_var_mean` (Var across inits, mean over qparams):\n\n"
    )
    headers = ["n_qubits \\ n_layers"] + [str(nl) for nl in nl_set]
    rows = []
    for nq in nq_set:
        row = [str(nq)]
        for nl in nl_set:
            cell = by_cell.get((nq, nl))
            row.append(_fmt(cell["grad_var_mean"], "sci") if cell else "—")
        rows.append(row)
    return head + _md_table(headers, rows)


_KIND_ORDER = {"local_sim": 0, "cloud_sim": 1, "qpu": 2}


def _overview_section(records: list[dict], details: dict[str, dict] | None = None) -> str:
    """One row per (backend, task, mode): the record with the most test inputs,
    and of those the latest."""
    details = details or {}
    chosen: dict[tuple, tuple] = {}
    for r in records:
        key = (r.get("backend"), r.get("task"), r.get("run_mode") or "train")
        rank = (r.get("n_test") or 0, r.get("timestamp_utc") or "")
        if key not in chosen or rank > chosen[key][0]:
            chosen[key] = (rank, r)
    picked = sorted(
        (r for _, r in chosen.values()),
        key=lambda r: (
            _KIND_ORDER.get(r.get("backend_kind"), 9),
            str(r.get("backend")),
            str(r.get("task")),
            str(r.get("run_mode") or "train"),
        ),
    )
    headers = [
        "backend",
        "kind",
        "task",
        "mode",
        "n_train/n_test",
        "shots",
        "q_test_acc",
        "cls_test_acc",
        "q_params",
        "cls_params",
        "q_wall_s",
        "turnaround_s",
        "billed_usd",
        "date_utc",
    ]
    rows = []
    for r in picked:
        q = r.get("quantum", {}) or {}
        c = r.get("classical_baseline", {}) or {}
        paid = r.get("backend_kind") in ("cloud_sim", "qpu")
        span = _task_times(r, details)[0] if paid else None
        # Records older than schema v3 do not store the split sizes; the number
        # of test inputs is the number of stored predictions.
        stored = ((r.get("predictions") or {}).get("quantum") or {}).get("y_true")
        n_test_stored = len(stored) if stored else None
        rows.append(
            [
                str(r.get("backend", "—")),
                str(r.get("backend_kind", "—")),
                str(r.get("task", "—")),
                str(r.get("run_mode") or "train"),
                f"{_fmt(r.get('n_train'))}/{_fmt(r.get('n_test') or n_test_stored)}",
                _fmt(r.get("shots")) if r.get("shots") is not None else "analytic",
                _fmt(q.get("final_test_acc"), "acc"),
                _fmt(c.get("final_test_acc"), "acc"),
                _fmt(r.get("quantum_total_params")),
                _fmt(r.get("classical_total_params")),
                _fmt(q.get("wall_time_s"), "wall"),
                _fmt(span, "wall"),
                _fmt((r.get("billing") or {}).get("billed_cost_usd"), "acc") if paid else "free",
                str(r.get("timestamp_utc", "—"))[:10],
            ]
        )
    return _md_table(headers, rows)


def _gradient_section(records: list[dict]) -> str:
    """One row per hardware or simulator gradient (qmlsurvey.gradient)."""
    header = (
        "| timestamp_utc | backend | shots | circuits | aws_tasks | billed_usd | cosine_all | "
        "cosine_circuit_weights | norm_ratio | signs_large | shot_noise_cosine_mean | "
        "shot_noise_cosine_min |"
    )
    rows = [header, "|" + "---|" * 12]
    for r in sorted(records, key=lambda r: r.get("timestamp_utc", "")):
        c = r.get("comparison_with_analytic") or {}
        ref = (r.get("shot_noise_reference") or {}).get("cosine") or {}
        billing = r.get("billing") or {}
        aws_tasks = sum(
            sum((st.get("tasks") or {}).values())
            for st in (billing.get("quantum_tasks_statistics") or {}).values()
        )
        rows.append(
            "| "
            + " | ".join(
                [
                    str(r.get("timestamp_utc", "—")),
                    str(r.get("backend", "—")),
                    _fmt(r.get("shots")),
                    _fmt((r.get("circuits") or {}).get("total")),
                    _fmt(aws_tasks or None),
                    _fmt(billing.get("billed_cost_usd"), "acc"),
                    _fmt(c.get("cosine"), "acc"),
                    _fmt(((c.get("groups") or {}).get("quantum_weights") or {}).get("cosine"), "acc"),
                    _fmt(c.get("norm_ratio"), "acc"),
                    _fmt(c.get("sign_agreement_large_entries"), "acc"),
                    _fmt(ref.get("mean"), "acc"),
                    _fmt(ref.get("min"), "acc"),
                ]
            )
            + " |"
        )
    return "\n".join(rows)


def main() -> None:
    items = _load_all()
    gradients: list[dict] = []
    cross_sim: list[dict] = []
    shot_noise: list[tuple[Path, dict]] = []
    trainability: list[tuple[Path, dict]] = []
    phase0: list[dict] = []
    cloud: list[dict] = []
    other: list[tuple[Path, dict]] = []
    # Task-details files by the record they belong to (scripts/fetch_task_details.py).
    details = {
        d["run_record"]: d
        for _, d in items
        if d.get("kind") == "braket_task_details" and d.get("run_record")
    }

    for p, d in items:
        # Per-cell trainability files have no schema_version / group; skip.
        if {"n_qubits", "n_layers", "grad_var_mean"}.issubset(d.keys()) and (
            "cells" not in d
        ):
            continue
        # Raw task data stored next to a record (scripts/fetch_task_details.py).
        if d.get("kind") in ("braket_task_details", "braket_task_details_set"):
            continue
        # One loss gradient through a backend (qmlsurvey.gradient).
        if d.get("kind") == "gradient_record":
            gradients.append(d)
            continue
        sv = d.get("schema_version")
        if sv not in SUPPORTED_SCHEMA:
            other.append((p, d))
            continue
        group = d.get("experiment_group")
        if group == "phase1-cross-sim":
            cross_sim.append(d)
        elif group == "phase1-shot-noise":
            shot_noise.append((p, d))
        elif group == "phase1-trainability":
            trainability.append((p, d))
        elif group == "phase0-reference":
            phase0.append(d)
        elif isinstance(group, str) and group.startswith(("phase2", "phase3", "phase4")):
            cloud.append({**d, "_file": p.name})
        else:
            other.append((p, d))

    lines: list[str] = [
        "# Results summary",
        "",
        "Auto-generated by `scripts/rollup.py`. Do not edit by hand — re-run "
        "the script after adding new results.",
        "",
    ]

    runs = phase0 + cross_sim + cloud
    if runs:
        lines += [
            "## Overview — one row per backend, task and mode",
            "",
            "Of the records for one backend, task and mode, the one with the most test "
            "inputs, and of those the latest; every record is in the sections below. "
            "`mode` is `train` when the model was trained on the backend, and "
            "`forward_only` when the weights were trained on analytic `default.qubit` and "
            "the backend only evaluated test inputs with them. `q_test_acc` is the hybrid "
            "model's test accuracy as that backend returned it and `cls_test_acc` the "
            "same-size classical network's on the same test inputs; `q_params` and "
            "`cls_params` are their trainable parameter counts. A row with a handful of "
            "test inputs was run to check task counts and cost, and says nothing about "
            "accuracy. One seed, one run per row. `q_wall_s` is the wall time of the "
            "quantum part as the runner measured it: the training for `train`, the "
            "submission, the wait and the forward pass for `forward_only`. "
            "`turnaround_s` is the time from the first Braket task being created to the "
            "last one ending (empty where it was not recorded). `billed_usd` is the Braket "
            "SDK tracker's figure. Rows are in the order local simulators, cloud "
            "simulators, QPUs.",
            "",
            _overview_section(runs, details),
            "",
        ]

    if phase0:
        lines += ["## Phase 0 — reference runs", "", _cross_sim_section(phase0), ""]

    if cross_sim:
        lines += ["## Phase 1 — cross-simulator matrix", "", _cross_sim_section(cross_sim), ""]

    for p, summary in shot_noise:
        rel = p.relative_to(ROOT).as_posix()
        lines += [
            f"## Phase 1 — shot-noise sweep (`{summary.get('task')}`)",
            "",
            f"Source: `{rel}`",
            "",
            _shot_noise_section(summary),
            "",
        ]

    for p, summary in trainability:
        rel = p.relative_to(ROOT).as_posix()
        lines += [
            "## Phase 1 — trainability / gradient-variance sweep",
            "",
            f"Source: `{rel}`",
            "",
            _trainability_section(summary),
            "",
        ]

    if cloud:
        lines += [
            "## Paid Braket runs (Phase 2 onward)",
            "",
            "Estimated vs executed task counts and estimated vs billed cost, per run. "
            "`billed_usd` is the Braket SDK tracker's figure. For the on-demand "
            "simulators it is built from the billed duration AWS reports. For a QPU "
            "it is one task fee plus shots per task, computed by the SDK and not "
            "read from the AWS bill. "
            "`billed_s` is AWS's billed execution duration (3 s minimum per task on "
            "the on-demand simulators). `tasks_span_s` is the time from the "
            "first task being created to the last one ending; `waiting_s` and "
            "`running_s` are the time the tasks spent before and in the "
            "RUNNING state, summed over tasks, as the Braket SDK reported "
            "them (schema v7 on; empty when RUNNING was not seen for every "
            "task). For records older than v7 `tasks_span_s` comes from the "
            "task-details file next to the record, where one was fetched, and "
            "there is no split. The state the SDK reports runs seconds behind "
            "AWS's own task timestamps (`docs/integration-notes/iqm_garnet.md`), "
            "so for a task of seconds read the span as the turnaround and do "
            "not read the split as time on the device. `avail_at_submit` is the device's "
            "`is_available` flag when the run started. `mode` is `train`, or "
            "`forward_only` when the weights were trained on analytic "
            "`default.qubit` and the device only evaluated the test split: "
            "`epochs` is then the reference training and `q_test_acc` is what "
            "the device returned. `executed` is PennyLane's count of device "
            "executions and `aws_tasks` is the Braket SDK tracker's count of "
            "tasks; they differ when the plugin bundles circuits into one "
            "program-set task. `noise` is the gate-depolarizing model injected "
            "into a density-matrix simulator, if any. `dz_sigma_rms` is the RMS "
            "difference between device and analytic ⟨Z⟩ in shot-noise units "
            "(forward-only records from schema v5 on); 1 is sampling error alone.",
            "",
            _cloud_section(cloud, details),
            "",
        ]

    if gradients:
        lines += [
            "## Phase 4 — one loss gradient through a backend",
            "",
            "One row per `*.gradient.json` record (`python -m qmlsurvey.gradient`): one "
            "training input, one forward circuit and the parameter-shift circuits, at the "
            "seeded initial weights unless the record says otherwise. `cosine_all` is the "
            "cosine between the backend's loss gradient and the exact one over every "
            "trainable parameter, `cosine_circuit_weights` over the circuit's own weights "
            "only, `norm_ratio` the backend's gradient norm over the exact one, and "
            "`signs_large` the share of large entries with the right sign. The two "
            "`shot_noise` columns are the same cosine for gradients taken on "
            "`default.qubit` at the same shot count: what sampling alone does. "
            "`billed_usd` is the Braket SDK tracker's figure, not the AWS bill. See "
            "`docs/integration-notes/training-on-qpu.md`.",
            "",
            _gradient_section(gradients),
            "",
        ]

    if other:
        lines += ["## Unrecognised result files", ""]
        for p, d in other:
            rel = p.relative_to(ROOT).as_posix()
            lines.append(
                f"- `{rel}` (schema_version={d.get('schema_version')!r}, "
                f"experiment_group={d.get('experiment_group')!r})"
            )
        lines.append("")

    OUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT_PATH.relative_to(ROOT).as_posix()}")
    print(
        f"  cloud records: {len(cloud)}  cross_sim records: {len(cross_sim)}  "
        f"shot_noise files: {len(shot_noise)}  "
        f"trainability files: {len(trainability)}  "
        f"phase0 records: {len(phase0)}  "
        f"gradient records: {len(gradients)}  "
        f"other: {len(other)}"
    )


if __name__ == "__main__":
    main()
