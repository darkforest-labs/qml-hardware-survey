"""
Thin wrapper that returns a PennyLane `Device` given a backend name from
`catalog.CATALOG`. Keeps the rest of the code base ignorant of which SDK it
is talking to.
"""
from __future__ import annotations

import os

import pennylane as qml

from .catalog import CATALOG, BackendInfo

# PennyLane 0.43 removed the top-level `qml.DeviceError`; it lives in
# `pennylane.exceptions` from 0.42 on. Fall back for anything older.
try:
    from pennylane.exceptions import DeviceError
except ImportError:  # pragma: no cover - pennylane < 0.42
    DeviceError = qml.DeviceError


class BackendUnavailable(RuntimeError):
    pass


# PennyLane 0.43 deprecated `shots` on a device: shots are a QNode setting now
# (`qml.set_shots`, present from 0.42). For the PennyLane-native simulators
# `get_device` therefore records the requested shots on the returned device
# instead of passing them to it, and `requested_shots` reads them back so
# `HybridModel` can apply them to its QNode. Callers keep one swap point and
# have no second `shots` argument to forget.
#
# Braket devices are different: the plugin (1.35.2) takes `shots` in its own
# constructor and fixes its supported observables and program-set support from
# that value at construction, so they still get shots there. PennyLane's
# legacy-device facade emits the same deprecation warning for them; that one is
# the plugin's to resolve, and the paid path stays as billed in sv1.md.
_QNODE_SHOTS = hasattr(qml, "set_shots")
_SHOTS_ATTR = "_qmlsurvey_shots"


def _native_sim(name: str, wires: int, shots: int | None):
    if shots is None or not _QNODE_SHOTS:  # analytic, or pennylane < 0.42
        return qml.device(name, wires=wires, shots=shots)
    dev = qml.device(name, wires=wires)
    setattr(dev, _SHOTS_ATTR, int(shots))
    return dev


def requested_shots(device) -> int | None:
    """Finite shot count a QNode on `device` should run with; None => analytic.

    Reads what `get_device` recorded for a PennyLane-native simulator, else the
    device's own `shots` (Braket devices, or a device built some other way).
    """
    shots = getattr(device, _SHOTS_ATTR, None)
    if shots is None:
        shots = getattr(device, "shots", None)
        shots = getattr(shots, "total_shots", shots)
    return int(shots) if shots else None


NOISE_KEYS = ("depolarizing_1q", "depolarizing_2q")


def _braket_noise_model(noise: dict[str, float]):
    """A deliberately simple Braket noise model from two probabilities.

    `depolarizing_1q` after every one-qubit gate, `depolarizing_2q` (two-qubit
    depolarizing) after every two-qubit gate. It acts on the circuit as
    written here, not on the longer native-gate circuit a QPU compiles it to,
    so it is a floor on what a device with those error rates would do, not a
    prediction of it.

    There is no readout-error term, on purpose. The PennyLane plugin applies
    the noise model before it attaches the observables, so a Braket readout
    noise (`ObservableCriteria`) finds nothing to act on and is dropped
    without a warning (checked on plugin 1.33.7, 1.35.2 and 1.36.1.post0; see
    docs/integration-notes/local-sims.md). A knob that does nothing would be
    worse than no knob.
    """
    from braket.circuits import Gate, Noise
    from braket.circuits.noise_model import GateCriteria, NoiseModel

    unknown = sorted(set(noise) - set(NOISE_KEYS))
    if unknown:
        raise ValueError(f"Unknown noise keys {unknown}; expected a subset of {NOISE_KEYS}")
    gates = [g for g in vars(Gate).values() if isinstance(g, type) and issubclass(g, Gate)]
    model = NoiseModel()
    if noise.get("depolarizing_1q"):
        one_q = [g for g in gates if g.fixed_qubit_count() == 1]
        model.add_noise(Noise.Depolarizing(noise["depolarizing_1q"]), GateCriteria(gates=one_q))
    if noise.get("depolarizing_2q"):
        two_q = [g for g in gates if g.fixed_qubit_count() == 2]
        model.add_noise(
            Noise.TwoQubitDepolarizing(noise["depolarizing_2q"]), GateCriteria(gates=two_q)
        )
    return model


def get_device(
    backend: str,
    wires: int,
    shots: int | None = None,
    noise: dict[str, float] | None = None,
):
    """
    Return a PennyLane device for `backend`.

    `noise` (see `_braket_noise_model`) injects a noise model. Only a
    density-matrix simulator can hold one: `dm1`, or `braket.local.qubit`,
    which then runs on the local density-matrix simulator instead of the
    state-vector one.

    `shots=None` => analytic mode (only valid on local simulators). For finite
    shots, build the QNode through `HybridModel` (or apply
    `qml.set_shots(qnode, shots=requested_shots(device))` yourself): on the
    PennyLane-native simulators the device alone does not carry them.
    """
    if backend not in CATALOG:
        raise KeyError(f"Unknown backend {backend!r}. See catalog.CATALOG.")
    info = CATALOG[backend]
    if noise and info.name not in ("braket.local.qubit", "dm1"):
        raise ValueError(
            f"Noise can only be injected on a density-matrix simulator "
            f"(dm1 or braket.local.qubit), not {backend!r}"
        )

    if info.name in ("default.qubit", "lightning.qubit"):
        return _native_sim(info.name, wires, shots)
    if info.name == "braket.local.qubit":
        local_kwargs: dict = {}
        try:
            if noise:
                local_kwargs = {"backend": "braket_dm", "noise_model": _braket_noise_model(noise)}
            return qml.device(
                "braket.local.qubit", wires=wires, shots=shots or 1000, **local_kwargs
            )
        except DeviceError as e:
            raise BackendUnavailable(
                "amazon-braket-pennylane-plugin not installed. "
                "Install with: pip install qmlsurvey[braket]"
            ) from e

    # Cloud sims and QPUs all go through braket.aws.qubit.
    if info.kind in ("cloud_sim", "qpu"):
        if shots is None:
            raise ValueError(f"{backend} requires explicit shots > 0")
        kwargs: dict = {}
        # Results land in S3. If QMLSURVEY_S3_BUCKET is set (see aws-setup.md §3)
        # use it; otherwise the Braket SDK falls back to its default
        # amazon-braket-<region>-<account> bucket. Either must start with
        # `amazon-braket-` (sv1.md finding #1).
        bucket = os.environ.get("QMLSURVEY_S3_BUCKET")
        if bucket:
            kwargs["s3_destination_folder"] = (bucket, f"qmlsurvey/{backend}")
        if noise:
            kwargs["noise_model"] = _braket_noise_model(noise)
        try:
            return qml.device(
                "braket.aws.qubit",
                device_arn=info.arn,
                wires=wires,
                shots=shots,
                **kwargs,
            )
        except DeviceError as e:
            raise BackendUnavailable(
                "amazon-braket-pennylane-plugin not installed. "
                "Install with: pip install qmlsurvey[braket]"
            ) from e

    raise BackendUnavailable(f"No device factory for {backend!r}")


def describe(backend: str) -> BackendInfo:
    return CATALOG[backend]


PROGRAM_SET_ACTION = "braket.ir.openqasm.program_set"


def plugin_bundles_program_sets(device) -> bool:
    """Whether this Braket plugin device will send a batch as one program set.

    The plugin decides when the device is created, from the device's
    properties. The attribute it keeps differs by version:
    ``_max_program_set_executables`` on 1.35 and 1.36, ``_supports_program_sets``
    on 1.33. On 1.35 and earlier ``qml.device`` returns a facade whose
    ``_device`` is the plugin device, so both objects are checked. Unknown
    versions answer False, which makes the caller refuse rather than guess.
    """
    for obj in (device, getattr(device, "_device", None)):
        if obj is None:
            continue
        if getattr(obj, "_max_program_set_executables", None) is not None:
            return True
        if getattr(obj, "_supports_program_sets", False) is True:
            return True
    return False


def device_snapshot(backend: str) -> dict:
    """Best-effort, free, read-only snapshot of a Braket device's current state.

    Returns ``{}`` for local simulators. For cloud sims and QPUs, returns
    status, ``is_available`` (inside an execution window right now), queue
    depth, qubit count, listed price, the UTC execution windows and, where the
    device advertises them, its program-set limits. Never raises: any failure
    is recorded under ``"error"`` so a RunRecord can still be written. Pattern
    borrowed from rydberg-playground's ``aquila_snapshot``.
    """
    info = CATALOG[backend]
    if info.kind == "local_sim" or not info.arn:
        return {}
    from datetime import datetime, timezone

    snap: dict = {
        "arn": info.arn,
        "captured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    try:
        from braket.aws import AwsDevice

        dev = AwsDevice(info.arn)
        snap["status"] = str(dev.status)
        snap["is_available"] = bool(dev.is_available)
        props = dev.properties
        svc = getattr(props, "service", None)
        if svc is not None:
            snap["execution_windows_utc"] = [
                {
                    "day": str(getattr(w.executionDay, "value", w.executionDay)),
                    "start": str(w.windowStartHour),
                    "end": str(w.windowEndHour),
                }
                for w in (svc.executionWindows or [])
            ]
            cost = getattr(svc, "deviceCost", None)
            if cost is not None:
                snap["listed_cost"] = {"price": float(cost.price), "unit": str(cost.unit)}
        for key, action in (getattr(props, "action", None) or {}).items():
            if str(getattr(key, "value", key)) == PROGRAM_SET_ACTION:
                limits = action.dict() if hasattr(action, "dict") else dict(action)
                snap["program_set"] = {
                    "max_executables": limits.get("maximumExecutables"),
                    "max_total_shots": limits.get("maximumTotalShots"),
                }
        paradigm = getattr(props, "paradigm", None)
        qc = getattr(paradigm, "qubitCount", None)
        if qc is not None:
            snap["qubit_count"] = int(qc)
        try:
            q = dev.queue_depth()
            snap["queue_depth"] = {
                str(getattr(k, "value", k)): v for k, v in q.quantum_tasks.items()
            }
        except Exception as e:  # noqa: BLE001 — queue depth is nice-to-have.
            snap["queue_error"] = repr(e)
    except Exception as e:  # noqa: BLE001 — snapshot must never block a run.
        snap["error"] = repr(e)
    return snap
