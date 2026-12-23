"""RunRecord schema round-trip + version-pin test."""
from __future__ import annotations

import importlib.util
import json
from dataclasses import asdict
from pathlib import Path

from qmlsurvey import RUNRECORD_SCHEMA_VERSION
from qmlsurvey.runner import RunRecord, TrainStats


def _make_record() -> RunRecord:
    stats = TrainStats(
        final_train_acc=0.9,
        final_test_acc=0.85,
        best_test_acc=0.88,
        final_loss=0.21,
        epochs=5,
        wall_time_s=1.5,
    )
    return RunRecord(
        schema_version=RUNRECORD_SCHEMA_VERSION,
        qmlsurvey_version="0.0.0-test",
        timestamp_utc="2026-01-01T00:00:00+00:00",
        backend="default.qubit",
        backend_kind="local_sim",
        task="parity",
        n_qubits=4,
        n_layers=2,
        shots=None,
        epochs=5,
        learning_rate=0.05,
        seed=0,
        estimated_cost_usd=0.0,
        quantum=stats,
        classical_baseline=stats,
        quantum_total_params=42,
        classical_total_params=44,
        environment={"python": "3.11.0", "platform": "test"},
    )


def test_schema_version_pinned():
    assert RUNRECORD_SCHEMA_VERSION == 7


def test_dataset_builder_takes_only_run_records():
    """The Phase-1 sweep summaries carry a schema_version but are not runs;
    gradient records and raw task data are not runs either."""
    path = Path(__file__).resolve().parents[1] / "scripts" / "build_hf_dataset.py"
    spec = importlib.util.spec_from_file_location("build_hf_dataset", path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    records = list(builder._iter_records())
    assert records, "expected the committed RunRecords"
    for run_id, rec in records:
        assert rec.get("backend") and "quantum" in rec, run_id
        assert rec.get("kind") is None, run_id
    assert not any("shot_noise" in run_id or run_id == "summary" for run_id, _ in records)


def test_rollup_accepts_the_current_schema():
    """A schema bump that the rollup does not know sends new records to its
    'other' bucket instead of their table (happened on the v4 bump)."""
    path = Path(__file__).resolve().parents[1] / "scripts" / "rollup.py"
    spec = importlib.util.spec_from_file_location("rollup", path)
    rollup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rollup)
    assert RUNRECORD_SCHEMA_VERSION in rollup.SUPPORTED_SCHEMA


def test_record_round_trips_through_json(tmp_path: Path):
    record = _make_record()
    out = record.write(out_dir=tmp_path)
    assert out.exists()
    payload = json.loads(out.read_text())
    assert payload["schema_version"] == RUNRECORD_SCHEMA_VERSION
    assert payload["quantum"]["queue_wait_s"] == 0.0
    assert payload["experiment_group"] == ""
    # v3 additive blocks default to empty.
    assert payload["device_snapshot"] == {}
    assert payload["device_executions"] == {}
    # v7 additive block; a local run has no Braket tasks to time.
    assert payload["task_timing"] == {}
    # v4 additive fields default to a plain training record.
    assert payload["run_mode"] == "train"
    assert payload["forward_only"] == {}
    # v5 additive field: no injected noise by default.
    assert payload["noise_model"] == {}
    # Round-trip equality (modulo dataclass <-> dict).
    assert payload == asdict(record)


def test_record_required_fields_present(tmp_path: Path):
    record = _make_record()
    payload = json.loads(record.write(out_dir=tmp_path).read_text())
    required = {
        "schema_version",
        "qmlsurvey_version",
        "timestamp_utc",
        "backend",
        "backend_kind",
        "task",
        "n_qubits",
        "n_layers",
        "shots",
        "epochs",
        "learning_rate",
        "seed",
        "estimated_cost_usd",
        "quantum",
        "classical_baseline",
        "quantum_total_params",
        "classical_total_params",
        "experiment_group",
        "notes",
        "environment",
    }
    assert required.issubset(payload.keys())
