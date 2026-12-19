"""Queue wait and running time taken from the Braket SDK's task events.

No AWS call is made: the SDK's own event objects are sent through its own
broadcast function, which is the path a real task uses.
"""

from __future__ import annotations

import json

import pytest

from qmlsurvey.timing import TaskTimeline, timed_braket_tracker

events = pytest.importorskip("braket.tracking.tracking_events")


def _clock(times):
    it = iter(times)
    return lambda: next(it)


def _created(key="task-a"):
    return events._TaskCreationEvent(arn=key, shots=400, is_job_task=False, device="device")


def _status(status, key="task-a"):
    return events._TaskStatusEvent(arn=key, status=status)


def _done(key="task-a"):
    return events._TaskCompletionEvent(arn=key, execution_duration=None, status="COMPLETED")


def test_wait_and_running_time_split_at_the_first_running_sighting():
    timeline = TaskTimeline(clock=_clock([100.0, 101.0, 102.0, 220.0, 221.0, 374.0, 375.0]))
    timeline.observe(_created())
    for status in ("QUEUED", "QUEUED", "RUNNING", "RUNNING", "COMPLETED"):
        timeline.observe(_status(status))
    timeline.observe(_done())  # after the download; must not move the end time
    s = timeline.summary()
    assert (s["n_tasks"], s["n_ended"], s["n_running_observed"]) == (1, 1, 1)
    assert s["created_to_running_s"] == {"sum": 120.0, "max": 120.0}
    assert s["running_to_ended_s"] == {"sum": 154.0, "max": 154.0}
    assert s["created_to_ended_s"] == {"sum": 274.0, "max": 274.0}
    assert s["span_s"] == 274.0
    # RUNNING could have begun any time in the 118 s before it was first seen,
    # and COMPLETED any time in the 153 s before that: the summary says so.
    assert s["max_poll_gap_s"] == 153.0
    assert s["first_created_utc"] == "1970-01-01T00:01:40+00:00"


def test_no_split_when_running_was_never_seen():
    timeline = TaskTimeline(clock=_clock([10.0, 11.0, 12.5, 12.6]))
    timeline.observe(_created())
    timeline.observe(_status("QUEUED"))
    timeline.observe(_status("COMPLETED"))
    timeline.observe(_done())
    s = timeline.summary()
    assert s["n_running_observed"] == 0
    assert s["created_to_ended_s"] == {"sum": 2.5, "max": 2.5}
    assert s["created_to_running_s"] is None
    assert s["running_to_ended_s"] is None


def test_split_is_withheld_unless_every_finished_task_showed_running():
    timeline = TaskTimeline(clock=_clock([0.0, 0.0, 1.0, 2.0, 3.0, 4.0]))
    timeline.observe(_created("a"))
    timeline.observe(_created("b"))
    timeline.observe(_status("RUNNING", "a"))
    timeline.observe(_status("COMPLETED", "a"))
    timeline.observe(_status("COMPLETED", "b"))  # never seen RUNNING
    timeline.observe(_status("QUEUED", "c"))  # created before tracking began, not finished
    s = timeline.summary()
    assert (s["n_tasks"], s["n_ended"], s["n_running_observed"]) == (3, 2, 1)
    assert s["created_to_ended_s"] == {"sum": 5.0, "max": 3.0}
    assert s["created_to_running_s"] is None


def test_summary_holds_no_task_identifier_and_no_events_means_empty():
    assert TaskTimeline().summary() == {}
    timeline = TaskTimeline()
    timeline.observe(_created("arn-with-an-account-id"))
    timeline.observe(_status("COMPLETED", "arn-with-an-account-id"))
    assert "arn-with-an-account-id" not in json.dumps(timeline.summary())


def test_a_malformed_event_is_ignored():
    timeline = TaskTimeline()
    timeline.observe(object())
    timeline.observe(None)
    assert timeline.summary() == {}


def test_the_tracker_times_tasks_and_still_counts_cost():
    from braket.tracking.tracking_context import broadcast_event

    tracker = timed_braket_tracker()
    tracker.start()
    try:
        broadcast_event(_created())
        for status in ("QUEUED", "RUNNING", "COMPLETED"):
            broadcast_event(_status(status))
        broadcast_event(_done())
    finally:
        tracker.stop()
    broadcast_event(_status("COMPLETED", "task-after-stop"))
    s = tracker.timeline.summary()
    assert (s["n_tasks"], s["n_running_observed"]) == (1, 1)
    assert tracker.quantum_tasks_statistics() == {"device": {"shots": 400, "tasks": {"COMPLETED": 1}}}


def test_a_cloud_run_writes_the_timing_into_its_record(tmp_path, monkeypatch):
    """The runner's cloud path, end to end, with nothing sent to AWS: the
    "sv1" backend is served by a local simulator and the tracker replays the
    events one finished task would produce."""
    from braket.tracking.tracking_context import broadcast_event

    from qmlsurvey import runner
    from qmlsurvey.backends import get_device

    def local_device(backend, wires, shots=None, noise=None):
        return get_device("default.qubit", wires=wires, shots=shots)

    def tracker_with_one_finished_task(receipt=None, label=None):
        tracker = timed_braket_tracker(receipt=receipt, label=label)
        tracker.timeline = TaskTimeline(clock=_clock([0.0, 5.0, 65.0, 95.0, 96.0]))
        sdk_start = tracker.start

        def start():
            sdk_start()
            broadcast_event(_created())
            for status in ("QUEUED", "RUNNING", "COMPLETED"):
                broadcast_event(_status(status))
            broadcast_event(_done())

        tracker.start = start
        return tracker

    monkeypatch.setattr(runner, "get_device", local_device)
    monkeypatch.setattr(runner, "device_snapshot", lambda backend: {})
    monkeypatch.setattr(runner, "timed_braket_tracker", tracker_with_one_finished_task)
    record = runner.run(
        backend="sv1", task="parity", epochs=1, shots=20, forward_only=True, n_test_subset=2,
        max_cost_usd=1.0, assume_yes=True, out_dir=tmp_path,
    )
    assert record.backend_kind == "cloud_sim"
    assert record.task_timing["created_to_ended_s"] == {"sum": 95.0, "max": 95.0}
    assert record.quantum.queue_wait_s == 65.0
    assert record.quantum.device_runtime_s == 30.0
    written = json.loads(next(tmp_path.glob("*.json")).read_text(encoding="utf-8"))
    assert written["schema_version"] == 7
    assert written["quantum"]["queue_wait_s"] == 65.0
    assert written["task_timing"]["n_running_observed"] == 1


def test_a_cloud_run_without_a_running_sighting_records_null_not_zero(tmp_path, monkeypatch):
    from qmlsurvey import runner
    from qmlsurvey.backends import get_device

    monkeypatch.setattr(
        runner, "get_device", lambda backend, wires, shots=None, noise=None: get_device(
            "default.qubit", wires=wires, shots=shots
        ),
    )
    monkeypatch.setattr(runner, "device_snapshot", lambda backend: {})
    record = runner.run(
        backend="sv1", task="parity", epochs=1, shots=20, forward_only=True, n_test_subset=2,
        max_cost_usd=1.0, assume_yes=True, out_dir=tmp_path,
    )
    assert record.task_timing == {}
    assert record.quantum.queue_wait_s is None
    assert record.quantum.device_runtime_s is None
