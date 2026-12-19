"""Raw task data stored next to a RunRecord must agree with that record."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
DETAILS = sorted((ROOT / "results").rglob("*.task_details.json"))


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _braket_sdk_installed() -> bool:
    try:
        import braket.circuits  # noqa: F401
        import braket.devices  # noqa: F401

        return True
    except ImportError:
        return False


def test_the_task_is_taken_from_the_receipt_not_from_a_search(tmp_path, monkeypatch):
    """On an account other projects use, "the latest task on that device" can
    be someone else's. With a receipt, AWS is not searched at all."""
    monkeypatch.delenv("QMLSURVEY_TASK_ARN", raising=False)
    find = _script("fetch_task_details")._find_task_arn
    receipt = tmp_path / "run.manifest.json"
    receipt.write_text(json.dumps({"task_arns": ["this-run"]}), encoding="utf-8")
    assert find(None, "device", None, receipt) == "this-run"
    for arns in ([], ["one", "two"]):
        receipt.write_text(json.dumps({"task_arns": arns}), encoding="utf-8")
        with pytest.raises(SystemExit, match="exactly one"):
            find(None, "device", None, receipt)


def test_angle_expressions_are_evaluated_without_eval():
    analyse = _script("analyse_task_details")
    assert analyse._angle("pi*(p_2/pi - 1)", {"p_2": 0.5}) == pytest.approx(0.5 - np.pi)
    assert analyse._angle("-0.5*pi", {}) == pytest.approx(-np.pi / 2)
    with pytest.raises(ValueError):
        analyse._angle("__import__('os').getcwd()", {})


@pytest.mark.parametrize("path", DETAILS, ids=lambda p: p.name)
def test_details_file_holds_no_account_identifier(path: Path):
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"(?<![\d.])\d{12}(?!\d)|s3://|quantum-task/|AKIA", text)


@pytest.mark.parametrize("path", DETAILS, ids=lambda p: p.name)
def test_counts_reproduce_the_record(path: Path):
    """<Z> recomputed from the raw counts is what the RunRecord stored, so the
    plugin's program-set result conversion and the wire order are right."""
    analyse = _script("analyse_task_details")
    details = json.loads(path.read_text(encoding="utf-8"))
    record = json.loads((path.parent / details["run_record"]).read_text(encoding="utf-8"))
    fwd = record["forward_only"]
    assert details["task"]["executable_count"] == len(details["executables"]) == fwd["n_inputs"]
    for i, ex in enumerate(details["executables"]):
        assert sum(ex["counts"].values()) == ex["shots"] == record["shots"]
        z = analyse.z_expectations(analyse.device_probabilities(details, i))
        assert np.allclose(z, fwd["device_expvals"][i], atol=1e-6)


@pytest.mark.parametrize("path", DETAILS, ids=lambda p: p.name)
def test_compiled_program_is_equivalent_to_the_submitted_one(path: Path):
    if not _braket_sdk_installed():
        pytest.skip("amazon-braket-sdk not installed")
    analyse = _script("analyse_task_details")
    details = json.loads(path.read_text(encoding="utf-8"))
    record = json.loads((path.parent / details["run_record"]).read_text(encoding="utf-8"))
    for i in range(len(details["executables"])):
        ideal = analyse.probabilities(analyse.submitted_circuit(details, i))
        compiled = analyse.probabilities(analyse.compiled_circuit(details, i))
        assert np.abs(ideal - compiled).max() < 1e-9
        # The submitted program is the trained model: same <Z> as the analytic reference.
        assert np.allclose(
            analyse.z_expectations(ideal), record["forward_only"]["reference_expvals"][i], atol=1e-4
        )
