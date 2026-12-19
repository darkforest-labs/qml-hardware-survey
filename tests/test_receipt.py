"""The receipt a cloud run keeps of its tasks (a braket-ledger manifest).

No AWS call is made. The "sv1" backend is served by a local simulator, and
the tracker replays the events the Braket SDK sends for a real task through
the SDK's own broadcast function.
"""

from __future__ import annotations

import json

import pytest

from qmlsurvey.timing import timed_braket_tracker

events = pytest.importorskip("braket.tracking.tracking_events")
ledger = pytest.importorskip("braket_ledger")

from braket.tracking.tracking_context import broadcast_event  # noqa: E402

# Stands in for a task ARN, which contains the AWS account id.
TASK = "arn-that-must-stay-out-of-the-record"


def _created(key=TASK):
    return events._TaskCreationEvent(arn=key, shots=400, is_job_task=False, device="device")


def _status(status, key=TASK):
    return events._TaskStatusEvent(arn=key, status=status)


def _done(key=TASK):
    return events._TaskCompletionEvent(arn=key, execution_duration=None, status="COMPLETED")


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _manifests(tmp_path):
    return sorted((tmp_path / "manifests").glob("*.manifest.json"))


def _local_sv1(monkeypatch):
    from qmlsurvey import runner
    from qmlsurvey.backends import get_device

    monkeypatch.setattr(
        runner,
        "get_device",
        lambda backend, wires, shots=None, noise=None: get_device(
            "default.qubit", wires=wires, shots=shots
        ),
    )
    monkeypatch.setattr(runner, "device_snapshot", lambda backend: {})
    return runner


def _tracker_that_replays(to_send, seen_at_start=None):
    """A stand-in for runner.timed_braket_tracker: the real tracker, which is
    sent `to_send` as soon as it starts."""

    def make(receipt=None, label=None):
        tracker = timed_braket_tracker(receipt=receipt, label=label)
        sdk_start = tracker.start

        def start():
            if seen_at_start is not None:
                seen_at_start.append(_read(receipt.path))
            sdk_start()
            for event in to_send:
                broadcast_event(event)

        tracker.start = start
        return tracker

    return make


def _run(runner, tmp_path, **overrides):
    kwargs = dict(
        backend="sv1", task="parity", epochs=1, shots=20, forward_only=True, n_test_subset=2,
        max_cost_usd=1.0, assume_yes=True, out_dir=tmp_path / "records",
    )
    return runner.run(**{**kwargs, **overrides})


def test_a_task_is_in_the_receipt_as_soon_as_it_is_created_and_only_once(tmp_path):
    receipt = ledger.open_manifest({"experiment": "test"}, tmp_path / "r.manifest.json")
    tracker = timed_braket_tracker(receipt=receipt, label="forward pass")
    tracker.start()
    try:
        broadcast_event(_created())
        # On disk before the task has left the queue: that is the point of it.
        assert _read(receipt.path)["task_arns"] == [TASK]
        for status in ("QUEUED", "RUNNING", "COMPLETED"):
            broadcast_event(_status(status))
        broadcast_event(_done())
        broadcast_event(_status("QUEUED", "second-task"))  # first seen through a poll
    finally:
        tracker.stop()
    written = _read(receipt.path)
    assert written["task_arns"] == [TASK, "second-task"]
    assert written["labels"] == ["forward pass", "forward pass"]
    assert tracker.receipt_errors == []
    # Timing and cost tracking are unchanged by the receipt.
    assert tracker.timeline.summary()["n_tasks"] == 2
    assert tracker.quantum_tasks_statistics()["device"]["tasks"] == {"COMPLETED": 1}


def test_a_receipt_that_cannot_be_written_does_not_end_the_wait(capsys):
    class BrokenReceipt:
        def record(self, arn, label=None):
            raise OSError("disk full")

    tracker = timed_braket_tracker(receipt=BrokenReceipt(), label="x")
    tracker.start()
    try:
        broadcast_event(_created())
        for status in ("QUEUED", "RUNNING", "COMPLETED"):
            broadcast_event(_status(status))  # must not raise
        broadcast_event(_done())
    finally:
        tracker.stop()
    assert tracker.receipt_errors == ["OSError: disk full"]  # reported once, not per poll
    assert capsys.readouterr().out.count("disk full") == 1
    assert tracker.timeline.summary()["n_running_observed"] == 1
    assert tracker.quantum_tasks_statistics()["device"]["tasks"] == {"COMPLETED": 1}


def test_a_cloud_run_opens_its_receipt_before_the_first_task_can_exist(tmp_path, monkeypatch):
    runner = _local_sv1(monkeypatch)
    at_start: list[dict] = []
    replay = [_created(), _status("QUEUED"), _status("RUNNING"), _status("COMPLETED"), _done()]
    monkeypatch.setattr(runner, "timed_braket_tracker", _tracker_that_replays(replay, at_start))
    record = _run(runner, tmp_path)

    (path,) = _manifests(tmp_path)
    assert path.name.startswith("sv1_parity_forward_only_")
    assert at_start[0]["task_arns"] == []  # the file was there, empty, before the tracker began
    written = _read(path)
    assert written["task_arns"] == [TASK]
    assert written["labels"] == ["forward pass over the test split: 2 inputs x 20 shots"]
    assert written["run"]["backend"] == "sv1"
    assert written["run"]["seed"] == 0
    assert written["run"]["quantum_init_params_sha256"] == record.init_params_sha256["quantum"]
    assert written["estimate"]["cost_usd"] == pytest.approx(record.estimated_cost_usd)
    assert written["estimate"]["max_cost_usd"] == 1.0
    assert written["git"] == record.git
    # The public record must not carry the task identifier.
    (record_file,) = (tmp_path / "records").glob("*.json")
    assert TASK not in record_file.read_text(encoding="utf-8")


def test_two_runs_never_share_a_receipt(tmp_path, monkeypatch):
    runner = _local_sv1(monkeypatch)
    _run(runner, tmp_path)
    _run(runner, tmp_path)
    assert len(_manifests(tmp_path)) == 2


def test_a_run_that_dies_while_waiting_leaves_its_tasks_in_the_receipt(
    tmp_path, monkeypatch, capsys
):
    runner = _local_sv1(monkeypatch)
    monkeypatch.setattr(
        runner, "timed_braket_tracker", _tracker_that_replays([_created(), _status("QUEUED")])
    )

    def killed(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(runner, "_forward_compare", killed)
    with pytest.raises(KeyboardInterrupt):
        _run(runner, tmp_path)

    (path,) = _manifests(tmp_path)
    assert _read(path)["task_arns"] == [TASK]
    assert not list((tmp_path / "records").glob("*.json"))  # no record was written
    out = capsys.readouterr().out
    assert "1 task(s) had already been created" in out
    assert f'braket-ledger pending "{path}"' in out


def test_no_receipt_when_the_cost_cap_stops_the_run(tmp_path, monkeypatch):
    runner = _local_sv1(monkeypatch)
    with pytest.raises(SystemExit, match="exceeds --max-cost-usd"):
        _run(runner, tmp_path, max_cost_usd=0.0)
    assert _manifests(tmp_path) == []


def test_a_receipt_that_cannot_be_started_stops_the_run_before_anything_is_sent(
    tmp_path, monkeypatch
):
    runner = _local_sv1(monkeypatch)
    started = []
    monkeypatch.setattr(
        runner, "timed_braket_tracker", lambda **kwargs: started.append(kwargs)
    )
    in_the_way = tmp_path / "a-file-not-a-folder"
    in_the_way.write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="Nothing was submitted"):
        _run(runner, tmp_path, manifest_dir=in_the_way)
    assert started == []  # the run never reached the point where tasks are created


def test_a_local_run_keeps_no_receipt(tmp_path):
    from qmlsurvey import runner

    runner.run(backend="default.qubit", task="parity", epochs=1, out_dir=tmp_path / "records")
    assert _manifests(tmp_path) == []


def test_the_ledger_and_the_catalog_agree_on_program_set_prices():
    """Two price tables kept by hand in two repositories: 52 inputs x 200 shots."""
    from qmlsurvey.catalog import estimate_cost_usd

    for backend, pricing, usd in (
        ("iqm_garnet", ledger.IQM_GARNET, 15.38),
        ("rigetti_cepheus", ledger.RIGETTI_CEPHEUS, 4.72),
    ):
        ours = estimate_cost_usd(backend, 200, n_tasks=52, program_set_executables=100)
        assert ours == pytest.approx(pricing.program_set_cost(200, 52))
        assert ours == pytest.approx(usd)
