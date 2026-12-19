"""Shared test setup."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def receipts_stay_in_the_test_folder(tmp_path, monkeypatch):
    """A cloud run writes a receipt of its tasks. In tests it goes to a
    temporary folder, never to the home directory."""
    monkeypatch.setenv("QMLSURVEY_MANIFEST_DIR", str(tmp_path / "manifests"))
