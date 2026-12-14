"""Forward-only mode and the worker cap. Local simulators only — no AWS calls."""
from __future__ import annotations

import json
import os

import pytest
import torch

from qmlsurvey import DEFAULT_MAX_WORKERS, max_workers
from qmlsurvey.runner import run

KW = dict(task="parity", epochs=3, seed=0, assume_yes=True)


def test_forward_only_runs_one_circuit_per_test_input(tmp_path):
    rec = run(
        backend="default.qubit", shots=200, out_dir=tmp_path, n_test_subset=4,
        forward_only=True, **KW,
    )
    assert rec.run_mode == "forward_only"
    assert rec.n_test == rec.estimated_tasks == 4
    assert rec.device_executions["executions"] == 4
    assert rec.device_executions["shots"] == 4 * 200
    # `quantum` is what the target returned: no training happened on it.
    assert rec.quantum.epochs == 0
    assert rec.quantum.final_train_acc is None and rec.quantum.final_loss is None
    fo = rec.forward_only
    assert fo["trained_on"] == "default.qubit"
    assert fo["training"]["epochs"] == 3
    assert fo["n_inputs"] == 4
    assert len(fo["device_expvals"]) == 4 and len(fo["device_expvals"][0]) == 4
    assert fo["shot_noise_sigma_max"] == pytest.approx(200**-0.5)
    # A noiseless simulator differs from the analytic values by shot noise only.
    assert 0 < fo["expval_abs_diff_max"] < 6 * fo["shot_noise_sigma_max"]
    assert set(rec.predictions) == {"quantum", "classical", "quantum_reference"}

    # The file must be strict JSON: "not measured" is null, never NaN.
    def _no_constants(name):
        raise AssertionError(f"non-standard JSON constant {name}")

    (path,) = tmp_path.glob("*.json")
    payload = json.loads(path.read_text(), parse_constant=_no_constants)
    assert payload["quantum"]["final_loss"] is None


def test_forward_only_single_input(tmp_path):
    rec = run(
        backend="default.qubit", shots=100, out_dir=tmp_path, n_test_subset=1,
        forward_only=True, **KW,
    )
    assert rec.device_executions["executions"] == 1
    assert len(rec.forward_only["device_expvals"]) == 1


def test_forward_only_on_an_analytic_target_reproduces_the_reference(tmp_path):
    rec = run(backend="lightning.qubit", shots=None, out_dir=tmp_path, forward_only=True, **KW)
    assert rec.forward_only["expval_abs_diff_max"] < 1e-5
    assert rec.forward_only["prediction_agreement"] == 1.0
    assert rec.quantum.final_test_acc == rec.forward_only["reference_test_acc"]


def test_forward_only_trains_exactly_like_a_normal_reference_run(tmp_path):
    """Same seed and config: the weights a forward-only run sends to the target
    are those of a plain default.qubit run, and so is the classical baseline."""
    normal = run(backend="default.qubit", shots=None, out_dir=tmp_path / "a", **KW)
    fwd = run(
        backend="default.qubit", shots=None, out_dir=tmp_path / "b", forward_only=True, **KW
    )
    assert normal.run_mode == "train" and normal.forward_only == {}
    assert fwd.init_params_sha256 == normal.init_params_sha256
    assert fwd.forward_only["training"]["final_loss"] == normal.quantum.final_loss
    assert fwd.quantum.final_test_acc == normal.quantum.final_test_acc
    assert fwd.classical_baseline.final_loss == normal.classical_baseline.final_loss


def test_max_workers_reads_the_environment(monkeypatch):
    cpus = os.cpu_count() or 1
    monkeypatch.delenv("QMLSURVEY_MAX_WORKERS", raising=False)
    assert max_workers() == min(DEFAULT_MAX_WORKERS, cpus)
    monkeypatch.setenv("QMLSURVEY_MAX_WORKERS", "2")
    assert max_workers() == min(2, cpus)
    monkeypatch.setenv("QMLSURVEY_MAX_WORKERS", "100000")
    assert max_workers() == cpus
    monkeypatch.setenv("QMLSURVEY_MAX_WORKERS", "0")
    assert max_workers() == 1
    monkeypatch.setenv("QMLSURVEY_MAX_WORKERS", "not-a-number")
    assert max_workers() == min(DEFAULT_MAX_WORKERS, cpus)


def test_torch_threads_are_capped():
    assert torch.get_num_threads() <= max_workers()


def _braket_installed() -> bool:
    try:
        import braket.pennylane_plugin  # noqa: F401

        return True
    except ImportError:
        return False


def test_forward_only_records_differences_in_shot_noise_units(tmp_path):
    rec = run(
        backend="default.qubit", shots=500, out_dir=tmp_path, forward_only=True, **KW,
    )
    fo = rec.forward_only
    # 52 inputs x 4 qubits of pure sampling error: the RMS sits near 1.
    assert 0.7 < fo["expval_diff_over_sigma_rms"] < 1.3
    assert fo["expval_diff_over_sigma_max"] >= fo["expval_diff_over_sigma_rms"]
    assert rec.noise_model == {}


def test_unknown_noise_terms_are_refused(tmp_path):
    """Readout noise in particular: the plugin would drop it silently."""
    if not _braket_installed():
        pytest.skip("amazon-braket-pennylane-plugin not installed")
    with pytest.raises(ValueError, match="Unknown noise keys"):
        run(
            backend="braket.local.qubit", shots=100, out_dir=tmp_path, forward_only=True,
            noise={"readout_bitflip": 0.03}, **KW,
        )


def test_noise_is_refused_on_a_state_vector_backend(tmp_path):
    with pytest.raises(ValueError, match="density-matrix"):
        run(
            backend="default.qubit", shots=100, out_dir=tmp_path, forward_only=True,
            noise={"depolarizing_1q": 0.01}, **KW,
        )


@pytest.mark.skipif(not _braket_installed(), reason="amazon-braket-pennylane-plugin not installed")
def test_injected_noise_shows_up_above_shot_noise(tmp_path):
    """Local density-matrix simulator: the same forward pass with and without
    injected noise. Only the noisy one may leave the shot-noise band."""
    common = dict(
        backend="braket.local.qubit", shots=500, n_test_subset=8, forward_only=True, **KW
    )
    clean = run(out_dir=tmp_path / "clean", **common)
    noise = {"depolarizing_1q": 0.02, "depolarizing_2q": 0.08}
    noisy = run(out_dir=tmp_path / "noisy", noise=noise, **common)
    assert noisy.noise_model == noise
    assert noisy.device_executions["executions"] == 8
    assert clean.forward_only["expval_diff_over_sigma_rms"] < 1.6
    assert noisy.forward_only["expval_diff_over_sigma_rms"] > 3.0
