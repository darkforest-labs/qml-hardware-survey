"""One loss gradient through a backend (`qmlsurvey.gradient`). Local simulators only."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from qmlsurvey import gradient
from qmlsurvey.gradient import (
    circuits_per_gradient,
    compare,
    estimate_gradient_cost,
    run_gradient,
)

ROOT = Path(__file__).resolve().parents[1]
PROGRAM_SETS = {"program_set": {"max_executables": 100, "max_total_shots": 200000}}


def _flat(record, block):
    return np.concatenate([np.asarray(v) for v in record[block]["gradient"].values()])


def test_one_gradient_is_one_forward_circuit_and_two_per_shifted_parameter():
    assert circuits_per_gradient(4, 2) == (1, 56)


def test_without_shots_the_gradient_is_the_exact_one(tmp_path):
    record = run_gradient(backend="default.qubit", task="parity", out_dir=tmp_path)
    c = record["comparison_with_analytic"]
    assert c["n_entries"] == 54
    assert c["cosine"] == pytest.approx(1.0, abs=1e-6)
    assert c["norm_ratio"] == pytest.approx(1.0, abs=1e-5)
    assert c["max_abs_difference"] < 1e-5
    assert record["shot_noise_reference"] == {}  # nothing to sample without shots
    assert record["billing"] == {} and record["task_timing"] == {}


def test_at_200_shots_it_runs_57_circuits_and_stays_close_to_the_exact_gradient(tmp_path):
    record = run_gradient(
        backend="default.qubit", task="parity", shots=200, repeats=5, out_dir=tmp_path
    )
    assert record["circuits"] == {"forward": 1, "backward": 56, "total": 57}
    assert record["device_executions"]["executions"] == 57
    assert record["parameters"] == {
        "quantum_weights": 24, "encoder.weight": 16, "encoder.bias": 4,
        "decoder.weight": 8, "decoder.bias": 2,
    }
    assert _flat(record, "device").size == _flat(record, "analytic").size == 54
    assert record["comparison_with_analytic"]["cosine"] > 0.9
    reference = record["shot_noise_reference"]
    assert reference["repeats"] == 5 and len(reference["gradients"]) == 5
    assert reference["cosine"]["min"] > 0.9
    # The file on disk is the record.
    written = json.loads(Path(record["_path"]).read_text(encoding="utf-8"))
    assert written["kind"] == "gradient_record" and written["record_version"] == 1
    assert written["device"]["gradient"] == record["device"]["gradient"]
    assert Path(record["_path"]).name.endswith("_default.qubit_parity.gradient.json")


def test_the_shot_noise_reference_is_reproducible(tmp_path):
    a = run_gradient(backend="default.qubit", task="parity", shots=50, repeats=2, out_dir=tmp_path / "a")
    b = run_gradient(backend="default.qubit", task="parity", shots=50, repeats=2, out_dir=tmp_path / "b")
    assert a["shot_noise_reference"]["gradients"] == b["shot_noise_reference"]["gradients"]


def test_the_gradient_is_taken_at_the_weights_the_run_records_start_from(tmp_path):
    record = run_gradient(backend="default.qubit", task="parity", out_dir=tmp_path)
    stored = sorted((ROOT / "results" / "phase3").rglob("*_parity.json"))
    assert stored, "expected the Phase 3 parity records in the repository"
    run_record = json.loads(stored[0].read_text(encoding="utf-8"))
    assert record["init_params_sha256"] == run_record["init_params_sha256"]["quantum"]
    assert record["weights_sha256"] == record["init_params_sha256"]  # --weights initial


def test_trained_weights_are_a_different_point_with_a_smaller_loss(tmp_path):
    record = run_gradient(
        backend="default.qubit", task="parity", weights="trained", epochs=10, out_dir=tmp_path
    )
    assert record["weights_sha256"] != record["init_params_sha256"]
    assert record["reference_training_epochs"] == 10
    assert record["analytic"]["loss"] < 0.65  # 0.696 at the initial weights


def test_a_qpu_gradient_is_priced_as_two_program_set_tasks():
    cepheus = estimate_gradient_cost("rigetti_cepheus", 200, 4, 2, PROGRAM_SETS)
    assert cepheus["aws_tasks"] == 2 and cepheus["circuits"] == 57
    assert cepheus["cost_usd"] == pytest.approx(2 * 0.30 + 57 * 200 * 0.000425)  # $5.445
    assert cepheus["upper_bound_usd"] == pytest.approx(57 * (0.30 + 200 * 0.000425))
    garnet = estimate_gradient_cost("iqm_garnet", 200, 4, 2, PROGRAM_SETS)
    assert garnet["cost_usd"] == pytest.approx(2 * 0.30 + 57 * 200 * 0.00145)  # $17.13


@pytest.mark.parametrize(
    "snapshot",
    [{}, {"program_set": {"max_executables": 50, "max_total_shots": 200000}},
     {"program_set": {"max_executables": 100, "max_total_shots": 10000}}],
    ids=["no program sets", "batch too large", "too many shots"],
)
def test_without_a_program_set_that_fits_the_price_is_one_fee_per_circuit(snapshot):
    estimate = estimate_gradient_cost("rigetti_cepheus", 200, 4, 2, snapshot)
    assert estimate["aws_tasks"] == 57 and estimate["upper_bound_usd"] is None
    assert estimate["cost_usd"] == pytest.approx(57 * (0.30 + 200 * 0.000425))


def test_a_local_gradient_is_free():
    assert estimate_gradient_cost("default.qubit", 200, 4, 2, {})["cost_usd"] == 0.0


def test_compare_reports_direction_size_and_signs():
    reference = {"quantum_weights": [1.0, 0.0, 0.1], "encoder.weight": [2.0], "decoder.bias": [0.0]}
    same = compare(reference, reference)
    assert same["cosine"] == pytest.approx(1.0) and same["norm_ratio"] == pytest.approx(1.0)
    half = compare({k: [0.5 * v for v in vs] for k, vs in reference.items()}, reference)
    assert half["cosine"] == pytest.approx(1.0) and half["norm_ratio"] == pytest.approx(0.5)
    flipped = compare({**reference, "encoder.weight": [-2.0]}, reference)
    assert flipped["n_large_entries"] == 2  # 2.0 and 1.0; 0.1 is under a quarter of the largest
    assert flipped["sign_agreement_large_entries"] == pytest.approx(0.5)
    assert flipped["groups"]["encoder"]["cosine"] == pytest.approx(-1.0)
    assert flipped["groups"]["decoder"]["cosine"] is None  # nothing to compare with zero


def _local_sv1(monkeypatch):
    from qmlsurvey.backends import get_device

    monkeypatch.setattr(
        gradient,
        "get_device",
        lambda backend, wires, shots=None, noise=None: get_device(
            "default.qubit", wires=wires, shots=shots
        ),
    )
    monkeypatch.setattr(gradient, "device_snapshot", lambda backend: {})


def test_a_cloud_gradient_keeps_a_receipt_and_is_stopped_by_the_cost_cap(tmp_path, monkeypatch):
    pytest.importorskip("braket_ledger")
    pytest.importorskip("braket.tracking")
    _local_sv1(monkeypatch)
    manifests = tmp_path / "manifests"
    # 57 one-circuit tasks on SV1: 57 x 3 s x $0.075/min.
    with pytest.raises(SystemExit, match="exceeds --max-cost-usd"):
        run_gradient(backend="sv1", task="parity", shots=20, max_cost_usd=0.10, assume_yes=True,
                     repeats=0, out_dir=tmp_path / "records")
    assert not manifests.exists() or not list(manifests.iterdir())

    record = run_gradient(backend="sv1", task="parity", shots=20, max_cost_usd=0.30,
                          assume_yes=True, repeats=0, out_dir=tmp_path / "records")
    assert record["estimate"]["aws_tasks"] == 57
    assert record["estimate"]["cost_usd"] == pytest.approx(57 * 0.05 * 0.075)
    (receipt,) = manifests.glob("sv1_parity_gradient_*.manifest.json")
    body = json.loads(receipt.read_text(encoding="utf-8"))
    assert body["run"]["run_mode"] == "gradient" and body["task_arns"] == []
    assert body["run"]["weights_sha256"] == record["weights_sha256"]


def test_a_qpu_gradient_is_refused_when_the_plugin_would_not_bundle(tmp_path, monkeypatch):
    _local_sv1(monkeypatch)
    monkeypatch.setattr(gradient, "device_snapshot", lambda backend: dict(PROGRAM_SETS))
    with pytest.raises(SystemExit, match="Nothing was submitted"):
        run_gradient(backend="rigetti_cepheus", task="parity", shots=200, max_cost_usd=5.50,
                     assume_yes=True, repeats=0, out_dir=tmp_path)
    assert not list(tmp_path.glob("*.json"))
