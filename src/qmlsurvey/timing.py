"""Queue wait and running time of Braket tasks, from the SDK's own task events.

The Braket SDK tells every registered tracker when it creates a task, each
time it reads the task's state while waiting for the result (about once a
second) and when the result has been downloaded. Recording the first time
each state is seen separates the time a task waited from the time it spent
in the RUNNING state. It needs no extra API call.

What the figures are:

* Times are on the local clock, at the moment the SDK reported the event.
* "Running" is the service's RUNNING state. For a QPU that includes whatever
  the provider does between taking the task off the queue and returning the
  result, not only the shots.
* A state is first seen at the first poll after the API began to report it,
  so each figure is late by up to the largest gap between two polls. The
  summary reports that gap. The API's own lag, below, comes on top.
* A task that goes from QUEUED to COMPLETED between two polls never shows a
  RUNNING state. Then only created-to-ended is known and the split is left
  empty instead of being guessed.
* The state the API reports lags the task's own timestamps. On IQM Garnet,
  2026-12-22, a task whose AWS metadata says it ended 9.3 s after creation
  was reported RUNNING from 9.9 s and COMPLETED at 23.5 s, with polls at most
  1.3 s apart. So the span is the turnaround the caller got, which is what it
  is for, and the split is when the caller saw the state change, not how long
  the device worked. For a wait of hours the difference does not matter.

Task identifiers are keys in memory only. They never appear in the summary:
a task ARN contains the AWS account id.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

TERMINAL_STATES = ("COMPLETED", "FAILED", "CANCELLED")


def _iso(epoch_s: float) -> str:
    return datetime.fromtimestamp(epoch_s, tz=timezone.utc).isoformat(timespec="seconds")


def _sum_max(values: list[float]) -> dict[str, float]:
    return {"sum": round(sum(values), 3), "max": round(max(values), 3)}


class TaskTimeline:
    """First time each state of each task was seen."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._tasks: dict[str, dict[str, Any]] = {}

    def observe(self, event: Any) -> None:
        """Record one SDK task event. Never raises: timing must not cost a run."""
        try:
            now = float(self._clock())
            key = event.arn
            status = getattr(event, "status", None)
            with self._lock:
                task = self._tasks.setdefault(
                    key, {"first_seen": now, "last_seen": now, "max_gap": 0.0, "states": {}}
                )
                if not any(s in task["states"] for s in TERMINAL_STATES):
                    task["max_gap"] = max(task["max_gap"], now - task["last_seen"])
                task["last_seen"] = now
                if type(event).__name__ == "_TaskCreationEvent":
                    task.setdefault("created", now)
                if status:
                    task["states"].setdefault(str(status), now)
        except Exception:  # noqa: BLE001 — see docstring.
            pass

    def summary(self) -> dict[str, Any]:
        """The RunRecord `task_timing` block; {} if no task was seen."""
        with self._lock:
            tasks = [{**t, "states": dict(t["states"])} for t in self._tasks.values()]
        if not tasks:
            return {}
        created = [t.get("created", t["first_seen"]) for t in tasks]
        ended, to_ended, to_running, running = [], [], [], []
        for t, c in zip(tasks, created):
            ends = [t["states"][s] for s in TERMINAL_STATES if s in t["states"]]
            if not ends:
                continue
            end = min(ends)
            ended.append(end)
            to_ended.append(end - c)
            run = t["states"].get("RUNNING")
            if run is not None:
                to_running.append(run - c)
                running.append(end - run)
        # The split is only a total when every finished task showed RUNNING.
        split = bool(ended) and len(running) == len(ended)
        return {
            "source": "Braket SDK task events, local clock",
            "n_tasks": len(tasks),
            "n_ended": len(ended),
            "n_running_observed": len(running),
            "first_created_utc": _iso(min(created)),
            "last_ended_utc": _iso(max(ended)) if ended else None,
            "span_s": round(max(ended) - min(created), 3) if ended else None,
            "created_to_ended_s": _sum_max(to_ended) if ended else None,
            "created_to_running_s": _sum_max(to_running) if split else None,
            "running_to_ended_s": _sum_max(running) if split else None,
            "max_poll_gap_s": round(max(t["max_gap"] for t in tasks), 3),
        }


def timed_braket_tracker(receipt: Any = None, label: Any = None):
    """A `braket.tracking.Tracker` that also keeps a `TaskTimeline` in `.timeline`.

    The cost tracking is unchanged. Start and stop it like the SDK's tracker.

    `receipt` is a braket-ledger manifest opened with `open_manifest`. When it
    is given, every task is written to that file the moment the SDK reports
    it, under `label`, so a process that dies while waiting leaves a list of
    the tasks it had already paid for. The PennyLane plugin submits inside its
    own call and returns only with the result, so this hook is the one place
    a task's identifier can be caught in time.
    """
    from braket.tracking import Tracker

    class TimedTracker(Tracker):
        def __init__(self) -> None:
            super().__init__()
            self.timeline = TaskTimeline()
            self.receipt = receipt
            self.receipt_label = label
            self.receipt_errors: list[str] = []

        def receive_event(self, event: Any) -> None:
            if self.receipt is not None:
                # Every event, not only the creation event: the receipt skips
                # a task it already has, and a task first seen through a
                # status poll is still worth recording.
                try:
                    self.receipt.record(event.arn, label=self.receipt_label)
                except Exception as exc:  # noqa: BLE001
                    # Raising here would end the caller's wait for a task that
                    # is still running and still billed.
                    message = f"{type(exc).__name__}: {exc}"
                    if message not in self.receipt_errors:
                        self.receipt_errors.append(message)
                        print(f"Receipt problem (the run continues): {message}")
            self.timeline.observe(event)
            super().receive_event(event)

    return TimedTracker()
