"""
Static metadata for known Braket backends.

This is a hand-maintained snapshot of AWS Braket device info. AWS is the source
of truth at runtime (`AwsDevice.properties`); this module exists only so we can
estimate costs and gate operations without a network round-trip.

Update as AWS changes pricing or device availability.

Snapshot as of 2026-12-13. Sources: AWS Braket pricing page
(<https://aws.amazon.com/braket/pricing/>) for the per-task fee and the
simulator minimum, and a live ``AwsDevice.get_devices`` +
``AwsDevice.properties`` sweep on 2026-12-13 for everything else. The
supported-devices doc was last read for the 2026-10-03 snapshot.
Notable changes since the 2026-10 snapshot:
  - None to this catalog's numbers: per-shot / per-minute prices, the $0.30
    task fee and API qubit counts are the same for every in-catalog device,
    and the non-retired roster is the same nine devices.
  - IonQ Forte-1 is OFFLINE again; Forte-Enterprise-1 is ONLINE.
  - Execution windows moved on Cepheus, Garnet and Emerald (Cepheus's daily
    gaps were 07-09 and 19-21 UTC, now 02-04 and 14-16). They are not stable
    over ten weeks, which is why they are fetched live and never copied here.
  - Every in-catalog QPU still advertises the program-set action
    (``maximumExecutables=100``); SV1 and DM1 still do not. The pricing page
    does not say how a program set is billed. (The developer guide does: one
    task fee per program set plus shots. The charges of 2026-12-14 and
    2026-12-22 on Cepheus and Garnet agree with it.)
Notable changes since the 2026-06 snapshot:
  - TN1 (tensor-network simulator) is RETIRED in every region; dropped.
  - Cepheus-1-108Q reports ``qubitCount=107`` via the API (108 nominal).
  - IonQ Forte-1 is back ONLINE alongside Forte-Enterprise-1.
  - Per-shot prices unchanged for every in-catalog QPU.
  - Every QPU publishes UTC *execution windows*
    (``properties.service.executionWindows``); outside them ``is_available``
    is False and tasks queue until the next window. ``backends.device_snapshot``
    fetches these live; do not hand-copy them here.
Notable changes since the 2026-04 snapshot:
  - IonQ Aria-1 retired from Braket; current IonQ QPU is Forte-1
    (also Forte-Enterprise-1), $0.08/shot.
  - Rigetti Cepheus-1-108Q (108 qubits) launched 2026-04-07 and replaces
    Ankaa-3; at $0.000425/shot it is now the cheapest gate-model QPU. Ankaa-3
    is now RETIRED (confirmed live via `braket search-devices` on 2026-06-19)
    and is dropped from this catalog.
  - New: AQT Ibex-Q1 (12-qubit trapped ion, EU) and IQM Emerald (54 qubits).
  - IQM Garnet unchanged at $0.00145/shot.
QuEra Aquila (neutral-atom / Analog Hamiltonian Simulation) is intentionally
omitted: it is not gate-based and is out of scope per ROADMAP.md.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

DeviceKind = Literal["local_sim", "cloud_sim", "qpu"]


@dataclass(frozen=True)
class BackendInfo:
    name: str
    kind: DeviceKind
    arn: str | None  # None for purely local
    qubits: int
    cost_per_shot_usd: float = 0.0
    cost_per_minute_usd: float = 0.0
    per_task_fee_usd: float = 0.0
    region: str = "local"
    notes: str = ""


CATALOG: dict[str, BackendInfo] = {
    # ---- Local (free) ----
    "default.qubit": BackendInfo(
        name="default.qubit",
        kind="local_sim",
        arn=None,
        qubits=24,
        notes="PennyLane reference simulator. Supports broadcasting + backprop.",
    ),
    "lightning.qubit": BackendInfo(
        name="lightning.qubit",
        kind="local_sim",
        arn=None,
        qubits=28,
        notes="C++ accelerated PennyLane simulator. adjoint diff supported.",
    ),
    "braket.local.qubit": BackendInfo(
        name="braket.local.qubit",
        kind="local_sim",
        arn=None,
        qubits=25,
        notes="Braket local SDK simulator. Useful as a Braket-fidelity sanity check.",
    ),
    # ---- Cloud simulators ----
    "sv1": BackendInfo(
        name="sv1",
        kind="cloud_sim",
        arn="arn:aws:braket:::device/quantum-simulator/amazon/sv1",
        qubits=34,
        cost_per_minute_usd=0.075,
        region="all",
        notes="State vector simulator. Good first cloud step.",
    ),
    "dm1": BackendInfo(
        name="dm1",
        kind="cloud_sim",
        arn="arn:aws:braket:::device/quantum-simulator/amazon/dm1",
        qubits=17,
        cost_per_minute_usd=0.075,
        region="all",
        notes="Density matrix simulator (noise modelling).",
    ),
    # ---- QPUs (gate-based, in-scope) ----
    # Ordered cheapest -> most expensive per shot. All carry a $0.30 per-task fee.
    "rigetti_cepheus": BackendInfo(
        name="rigetti_cepheus",
        kind="qpu",
        arn="arn:aws:braket:us-west-1::device/qpu/rigetti/Cepheus-1-108Q",
        qubits=107,  # API reports 107 usable of 108 nominal (2026-10-03)
        cost_per_shot_usd=0.000425,
        per_task_fee_usd=0.30,
        region="us-west-1",
        notes="Superconducting, 3x4 array of 9-qubit chiplets. Launched "
        "2026-04-07, replaces Ankaa-3. Cheapest gate-model QPU.",
    ),
    "iqm_garnet": BackendInfo(
        name="iqm_garnet",
        kind="qpu",
        arn="arn:aws:braket:eu-north-1::device/qpu/iqm/Garnet",
        qubits=20,
        cost_per_shot_usd=0.00145,
        per_task_fee_usd=0.30,
        region="eu-north-1",
        notes="Superconducting, EU region.",
    ),
    "iqm_emerald": BackendInfo(
        name="iqm_emerald",
        kind="qpu",
        arn="arn:aws:braket:eu-north-1::device/qpu/iqm/Emerald",
        qubits=54,
        cost_per_shot_usd=0.0016,
        per_task_fee_usd=0.30,
        region="eu-north-1",
        notes="Superconducting, EU region. Larger successor to Garnet.",
    ),
    "aqt_ibex_q1": BackendInfo(
        name="aqt_ibex_q1",
        kind="qpu",
        arn="arn:aws:braket:eu-north-1::device/qpu/aqt/Ibex-Q1",
        qubits=12,
        cost_per_shot_usd=0.0235,
        per_task_fee_usd=0.30,
        region="eu-north-1",
        notes="Trapped ion (Ca-40), all-to-all connectivity, EU region "
        "(Innsbruck). First EU-hosted trapped-ion device on Braket.",
    ),
    "ionq_forte_1": BackendInfo(
        name="ionq_forte_1",
        kind="qpu",
        arn="arn:aws:braket:us-east-1::device/qpu/ionq/Forte-1",
        qubits=36,
        cost_per_shot_usd=0.08,
        per_task_fee_usd=0.30,
        region="us-east-1",
        notes="Trapped ion, all-to-all connectivity. Replaces Aria-1 (retired). "
        "OFFLINE on 2026-12-13 (ONLINE on 2026-10-03, OFFLINE in 2026-06). "
        "Forte-Enterprise-1 (.../qpu/ionq/Forte-Enterprise-1) is a sibling at "
        "the same per-shot price with a near-24/7 execution window.",
    ),
}


# Cloud simulators bill per-minute with a 3-second minimum *per task*.
CLOUD_SIM_MIN_TASK_MINUTES = 0.05  # 3 s


def estimate_cost_usd(
    backend: str,
    shots: int,
    n_tasks: int = 1,
    estimated_runtime_minutes: float = CLOUD_SIM_MIN_TASK_MINUTES,
    program_set_executables: int | None = None,
) -> float:
    """Estimate the USD cost of a run.

    Cost scales with ``n_tasks``, not just ``shots``. Each Braket quantum task
    is billed independently, and a broadcasted forward over a batch of B inputs
    submits B tasks; parameter-shift gradients and multiple epochs multiply this
    further. Calibrated against a real SV1 run — 2 broadcast inputs billed
    $0.0075 = ``2 x max(3 s, runtime) x $0.075/min`` — see
    ``docs/integration-notes/sv1.md``.

    - ``qpu``:       ``n_tasks x (cost_per_shot x shots + per_task_fee)``
    - ``qpu`` with ``program_set_executables``:
      ``n_tasks x cost_per_shot x shots + ceil(n_tasks / program_set_executables) x per_task_fee``
    - ``cloud_sim``: ``n_tasks x max(3 s, runtime) x cost_per_minute``

    The ``cloud_sim`` branch is billed-and-reconciled (SV1 and DM1 calls).

    The plain ``qpu`` branch charges one task fee per circuit. That is an
    **upper bound**: every in-catalog QPU advertises Braket *program sets* (up
    to 100 executables per task) and the PennyLane plugin sends a batch as one
    program set when the device supports them. AWS documents the price as
    "With program sets, you pay only one per-task fee plus per-shot fees based
    on the total shots across all programs"
    (https://docs.aws.amazon.com/braket/latest/developerguide/braket-batching-tasks.html,
    read 2026-12-14), and the first QPU call (Cepheus, 2026-12-14) did go out
    as one task for 4 circuits. Pass ``program_set_executables`` (the device's
    limit) only when the caller knows the circuits will be sent as program
    sets; the runner does so for a forward-only batch that fits in a single
    program set, and nowhere else. AWS's billing estimate for the account,
    read 2026-12-19, rose by exactly this price after each of the two Cepheus
    calls (``docs/integration-notes/rigetti_cepheus.md``, Spend).

    Callers issuing multi-task runs (any batch > 1, any gradient, any epoch
    count) MUST pass the real ``n_tasks``; the default of 1 only covers a single
    single-input task and will under-estimate otherwise. Never raise a cost cap
    to make a run fit — fix the ``n_tasks`` estimate instead.
    """
    info = CATALOG[backend]
    if info.kind == "qpu":
        if program_set_executables:
            billable_tasks = math.ceil(n_tasks / program_set_executables)
            return info.cost_per_shot_usd * shots * n_tasks + info.per_task_fee_usd * billable_tasks
        per_task = info.cost_per_shot_usd * shots + info.per_task_fee_usd
        return per_task * n_tasks
    if info.kind == "cloud_sim":
        per_task_minutes = max(CLOUD_SIM_MIN_TASK_MINUTES, estimated_runtime_minutes)
        return info.cost_per_minute_usd * per_task_minutes * n_tasks
    return 0.0


def estimate_task_count(
    n_train: int,
    n_test: int,
    n_qubits: int,
    n_layers: int,
    epochs: int,
) -> int:
    """Device executions (= Braket tasks) a ``runner.run`` training job submits.

    Assumes the finite-shot path, where ``HybridModel`` expands the batch into
    one tape per input (see ``model.py``). Per epoch, ``runner._train`` does:

    - one forward + parameter-shift backward on the train set:
      ``n_train x (1 + 2 x P)`` with ``P = n_qubits + 3 x n_layers x n_qubits``
    - one no-grad eval pass over train and test: ``n_train + n_test``

    plus a final predictions pass over the test set (``n_test``). Verified
    exactly against ``qml.Tracker`` on ``default.qubit`` and
    ``braket.local.qubit`` at shots=200 (2026-10-03), and against the Braket
    bill on SV1 (120 predicted, 120 billed, 2026-10-04). On QPUs this is the
    number of *circuits*, which equals the number of billed tasks only if the
    device does not bundle them into program sets (see ``estimate_cost_usd``). Analytic local
    simulators execute the broadcasted tape once per call instead, but they
    are free, so the over-count is harmless there.
    """
    p = n_qubits + 3 * n_layers * n_qubits
    per_epoch = n_train * (1 + 2 * p) + n_train + n_test
    return epochs * per_epoch + n_test


def list_backends(kind: DeviceKind | None = None) -> list[BackendInfo]:
    if kind is None:
        return list(CATALOG.values())
    return [b for b in CATALOG.values() if b.kind == kind]
