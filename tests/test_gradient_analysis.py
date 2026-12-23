"""A stored hardware gradient must follow from the raw counts stored next to it."""

from __future__ import annotations

import copy
import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
RECORDS = sorted(
    p for p in (ROOT / "results").rglob("*.gradient.json")
    if p.with_name(p.stem + ".tasks.json").exists()
)


def _analysis():
    spec = importlib.util.spec_from_file_location("analyse_gradient", ROOT / "scripts" / "analyse_gradient.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load(path: Path):
    record = json.loads(path.read_text(encoding="utf-8"))
    tasks = json.loads(path.with_name(path.stem + ".tasks.json").read_text(encoding="utf-8"))
    return record, tasks


def _flat(gradient):
    return np.concatenate([np.asarray(v) for v in gradient.values()])


def test_there_are_stored_hardware_gradients_to_check():
    assert RECORDS, "expected the Phase 4 gradient records and their raw task data"


@pytest.mark.parametrize("path", RECORDS, ids=lambda p: p.name)
def test_gradient_files_hold_no_account_identifier(path: Path):
    for file in (path, path.with_name(path.stem + ".tasks.json")):
        text = file.read_text(encoding="utf-8")
        assert not re.search(r"(?<![\d.])\d{12}(?!\d)|s3://|quantum-task/|AKIA", text)


@pytest.mark.parametrize("path", RECORDS, ids=lambda p: p.name)
def test_the_raw_data_is_one_forward_circuit_and_two_shifted_circuits_per_angle(path: Path):
    record, tasks = _load(path)
    forward, shifted = tasks["tasks"]
    assert len(forward["executables"]) == record["circuits"]["forward"] == 1
    assert len(shifted["executables"]) == record["circuits"]["backward"] == 56
    for task in tasks["tasks"]:
        assert task["task"]["status"] == "COMPLETED"
        assert task["task"]["shots_successful"] == task["task"]["shots_requested"]
        for executable in task["executables"]:
            assert sum(executable["counts"].values()) == executable["shots"] == record["shots"]


@pytest.mark.parametrize("path", RECORDS, ids=lambda p: p.name)
def test_the_recorded_gradient_follows_from_the_raw_counts(path: Path):
    """The record's gradient came out of PennyLane and PyTorch during the run.
    Here it is rebuilt by hand: parameter-shift differences of the stored
    counts, then the chain rule through the encoder and decoder."""
    analysis = _analysis()
    record, tasks = _load(path)
    out = analysis.analyse(record, tasks)
    assert np.allclose(out["forward"]["device"], record["device"]["expvals"], atol=1e-6)
    assert out["loss"] == pytest.approx(record["device"]["loss"], abs=1e-6)
    assert list(out["gradient"]) == list(record["device"]["gradient"])
    assert np.allclose(_flat(out["gradient"]), _flat(record["device"]["gradient"]), atol=1e-6)
    # And the exact side of the comparison is the record's analytic block.
    assert np.allclose(out["forward"]["exact"], record["analytic"]["expvals"], atol=1e-5)


@pytest.mark.parametrize("path", RECORDS[:1], ids=lambda p: p.name)
def test_the_check_notices_changed_counts(path: Path):
    analysis = _analysis()
    record, tasks = _load(path)
    changed = copy.deepcopy(tasks)
    executable = changed["tasks"][1]["executables"][10]
    outcome, count = max(executable["counts"].items(), key=lambda kv: kv[1])
    flipped = "".join("1" if ch == "0" else "0" for ch in outcome)
    executable["counts"][flipped] = executable["counts"].get(flipped, 0) + count
    executable["counts"][outcome] = 0
    out = analysis.analyse(record, changed)
    assert np.abs(_flat(out["gradient"]) - _flat(record["device"]["gradient"])).max() > 1e-3

    reordered = copy.deepcopy(tasks)
    ex = reordered["tasks"][1]["executables"]
    ex[0], ex[1] = ex[1], ex[0]
    with pytest.raises(ValueError, match="not the forward circuit"):
        analysis.analyse(record, reordered)


def test_the_jacobian_from_exact_probabilities_is_the_exact_jacobian():
    """The parameter-shift arithmetic itself, with no hardware and no sampling:
    feed the rebuild exact outcome probabilities and it must return the exact
    Jacobian and the exact loss gradient."""
    if not RECORDS:
        pytest.skip("no stored gradient to take the model from")
    analysis = _analysis()
    record, _ = _load(RECORDS[0])
    model, x, y = analysis.model_of(record)
    theta0 = analysis.circuit_angles(model, x).detach().double()
    n = model.n_qubits

    def exact_z(theta):
        import math

        import torch

        out = model._qnode(theta[:n].unsqueeze(0) / math.pi, theta[n:].reshape(model.quantum_weights.shape))
        return torch.stack([o.reshape(()) for o in out]).detach().double().numpy()

    jacobian = np.zeros((n, len(theta0)))
    for k in range(len(theta0)):
        up, down = theta0.clone(), theta0.clone()
        up[k] += analysis.SHIFT
        down[k] -= analysis.SHIFT
        jacobian[:, k] = (exact_z(up) - exact_z(down)) / 2.0
    z_exact, j_exact = analysis.exact_forward_and_jacobian(model, x)
    assert np.allclose(jacobian, j_exact, atol=1e-6)
    _, gradient = analysis.loss_gradient_from(model, x, y, z_exact, jacobian)
    assert np.allclose(_flat(gradient), _flat(record["analytic"]["gradient"]), atol=1e-5)
