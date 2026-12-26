"""Checks on `analysis/`: its simulator against the Braket SDK's, and no account identifier."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "analysis"
FASTSIM = ANALYSIS / "2026-12-25-stored-counts" / "fastsim.py"
DETAILS = sorted((ROOT / "results" / "phase3").rglob("*.task_details.json"))
N = 4


def _braket_sdk_installed() -> bool:
    try:
        import braket.circuits  # noqa: F401
        import braket.devices  # noqa: F401

        return True
    except ImportError:
        return False


needs_braket = pytest.mark.skipif(not _braket_sdk_installed(), reason="Braket SDK not installed")


@pytest.fixture
def sims(monkeypatch):
    """`fastsim` and the repository's own circuit builder, as the analysis scripts import them."""
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("fastsim", FASTSIM)
    fastsim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fastsim)
    import analyse_task_details as atd

    return fastsim, atd


def test_there_are_stored_forward_tasks_to_check():
    assert len(DETAILS) == 4


@needs_braket
@pytest.mark.parametrize("path", DETAILS, ids=lambda p: p.name[:40])
def test_fastsim_agrees_with_the_braket_simulator(path: Path, sims):
    """Submitted program, compiled program, and compiled program with calibration noise."""
    fastsim, atd = sims
    details = json.loads(path.read_text(encoding="utf-8"))
    noise = atd.calibration_noise(details)
    index = len(details["executables"]) - 1
    assert fastsim.check_against_braket(atd.submitted_circuit(details, index), N, False) < 1e-9
    assert fastsim.check_against_braket(atd.compiled_circuit(details, index), N, False) < 1e-9
    assert fastsim.check_against_braket(atd.compiled_circuit(details, index, noise), N, True) < 1e-9


@needs_braket
@pytest.mark.parametrize("path", DETAILS, ids=lambda p: p.name[:40])
def test_the_numpy_only_path_agrees_with_the_circuit_path(path: Path, sims):
    """`program_from_qasm` parses the stored OpenQASM itself; it must give what the
    Braket circuit objects give, at the published noise and at a scaled one."""
    fastsim, atd = sims
    details = json.loads(path.read_text(encoding="utf-8"))
    noise = atd.calibration_noise(details)
    for index in (0, len(details["executables"]) - 1):
        exact = fastsim.Program(atd.submitted_circuit(details, index), N).probabilities()
        parsed = fastsim.program_from_qasm(details, index, compiled=False).probabilities()
        assert np.abs(exact - parsed).max() < 1e-12
        from_circuit = fastsim.Program(atd.compiled_circuit(details, index, noise), N)
        from_text = fastsim.program_from_qasm(details, index, compiled=True, noise=noise)
        for scale in (1.0, 2.5):
            difference = from_circuit.probabilities(scale) - from_text.probabilities(scale)
            assert np.abs(difference).max() < 1e-12


def test_analysis_files_hold_no_account_identifier():
    files = [
        p
        for p in ANALYSIS.rglob("*")
        if p.is_file()
        and p.suffix in {".py", ".json", ".md"}
        and "data" not in p.parts
        and "__pycache__" not in p.parts
    ]
    files.append(ROOT / "docs" / "reanalysis-2026-12-25.md")
    files.extend((ROOT / "docs" / "arxiv-scan-2026-12-25").glob("*.md"))
    assert len(files) > 26
    for file in files:
        text = file.read_text(encoding="utf-8")
        found = re.search(r"(?<![\d.])\d{12}(?!\d)|s3://|quantum-task/|AKIA", text)
        assert not found, f"{file.relative_to(ROOT)}: {found.group(0)!r}"
