"""Save the raw data of a completed Braket program-set task next to its RunRecord.

A RunRecord keeps the per-qubit expectation values. This keeps what they were
computed from, so the run can be re-analysed without AWS access: the counts of
every executable, the program that was submitted, the native program the
device compiled it to, the task's timing, and the published calibration of
the physical qubits it ran on.

Read-only and free (one task lookup, one result download, one device lookup).
Nothing written here identifies the account: no task ARN, no bucket name.

    python scripts/fetch_task_details.py --backend rigetti_cepheus \
        --record results/phase3/cepheus_forward/<record>.json

Name the task with `--manifest`, the receipt the runner wrote for the run: on
an account that other projects also use, that is the only way to be sure the
task is this run's. Without it the task is the most recent one on that device,
or the one whose creation time starts with `--created-utc` (e.g.
2026-12-14T01:56). `QMLSURVEY_TASK_ARN` overrides all three. Analyse the
output with `scripts/analyse_task_details.py`.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import json
import os
import re
from pathlib import Path
from typing import Any

from qmlsurvey.backends import describe

DETAILS_KIND = "braket_task_details"
DETAILS_VERSION = 1


def _iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds")


def _find_task_arn(
    client, device_arn: str, created_prefix: str | None, manifest: Path | None = None
) -> str:
    env = os.environ.get("QMLSURVEY_TASK_ARN")
    if env:
        return env
    if manifest is not None:
        arns = json.loads(manifest.read_text(encoding="utf-8")).get("task_arns") or []
        if len(arns) != 1:
            raise SystemExit(
                f"The receipt lists {len(arns)} tasks; this script reads a run of exactly one."
            )
        return arns[0]
    found = client.search_quantum_tasks(
        filters=[{"name": "deviceArn", "operator": "EQUAL", "values": [device_arn]}],
        maxResults=100,
    ).get("quantumTasks", [])
    if created_prefix:
        found = [t for t in found if _iso(t["createdAt"]).startswith(created_prefix)]
    if not found:
        raise SystemExit("No matching task on that device.")
    return max(found, key=lambda t: t["createdAt"])["quantumTaskArn"]


def _calibration(device, physical: list[int], pairs: list[tuple[int, int]]) -> dict[str, Any]:
    """Published fidelities for the qubits and pairs used, as of now."""
    std = getattr(device.properties, "standardized", None)
    if std is None:
        return {}
    std = std.dict()
    one, two = std.get("oneQubitProperties") or {}, std.get("twoQubitProperties") or {}

    def fid(entries: list[dict], kind: str) -> float | None:
        return next((f["fidelity"] for f in entries if f["fidelityType"]["name"] == kind), None)

    out: dict[str, Any] = {
        "fetched_utc": _iso(dt.datetime.now(dt.timezone.utc)),
        "properties_updated_utc": str(getattr(device.properties.service, "updatedAt", "")),
        "qubits": {},
        "pairs": {},
    }
    for q in physical:
        p = one.get(str(q))
        if not p:
            continue
        out["qubits"][str(q)] = {
            "T1_s": p["T1"]["value"],
            "T2_s": p["T2"]["value"],
            "randomized_benchmarking": fid(p["oneQubitFidelity"], "RANDOMIZED_BENCHMARKING"),
            "simultaneous_randomized_benchmarking": fid(
                p["oneQubitFidelity"], "SIMULTANEOUS_RANDOMIZED_BENCHMARKING"
            ),
            "readout": fid(p["oneQubitFidelity"], "READOUT"),
        }
    for a, b in pairs:
        key = next((k for k in (f"{a}-{b}", f"{b}-{a}") if k in two), None)
        if key:
            out["pairs"][f"{min(a, b)}-{max(a, b)}"] = {
                g["gateName"]: g["fidelity"] for g in two[key]["twoQubitGateFidelity"]
            }

    def median(values: list[float]) -> float | None:
        values = sorted(v for v in values if v is not None)
        return values[len(values) // 2] if values else None

    out["device_medians"] = {
        "simultaneous_randomized_benchmarking": median(
            [fid(v["oneQubitFidelity"], "SIMULTANEOUS_RANDOMIZED_BENCHMARKING") for v in one.values()]
        ),
        "readout": median([fid(v["oneQubitFidelity"], "READOUT") for v in one.values()]),
        "CZ": median(
            [g["fidelity"] for v in two.values() for g in v["twoQubitGateFidelity"] if g["gateName"] == "CZ"]
        ),
    }
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--backend", required=True, help="Catalog name of the QPU, e.g. rigetti_cepheus.")
    p.add_argument("--record", required=True, type=Path, help="The RunRecord this task belongs to.")
    p.add_argument("--created-utc", default=None, help="Prefix of the task's creation time, to pick one.")
    p.add_argument(
        "--manifest", type=Path, default=None,
        help="The receipt the runner wrote for this run; its one task is the task read.",
    )
    p.add_argument("--queue-csv", type=Path, default=None, help="Optional queue samples to embed.")
    args = p.parse_args()

    import boto3
    from braket.aws import AwsDevice, AwsQuantumTask, AwsSession

    info = describe(args.backend)
    region = info.arn.split(":")[3]
    session = AwsSession(boto_session=boto3.Session(region_name=region))
    client = boto3.client("braket", region_name=region)
    arn = _find_task_arn(client, info.arn, args.created_utc, args.manifest)
    md = client.get_quantum_task(quantumTaskArn=arn)
    if md["status"] != "COMPLETED":
        raise SystemExit(f"Task is {md['status']}, not COMPLETED.")
    result = AwsQuantumTask(arn, aws_session=session).result()
    if not hasattr(result, "entries"):
        raise SystemExit("Not a program-set result; this script only handles program sets.")

    executables, compiled = [], []
    for i, entry in enumerate(result.entries):
        ex = entry.entries[0]
        meta = entry.additional_metadata
        rigetti = getattr(meta, "rigettiMetadata", None) if meta else None
        compiled.append(getattr(rigetti, "compiledProgram", None))
        executables.append(
            {
                "index": i,
                "shots": int(sum(ex.counts.values())),
                "measured_qubits": [int(q) for q in ex.measured_qubits],
                "inputs": {k: float(v) for k, v in ex.inputs.items()},
                "counts": dict(sorted(ex.counts.items())),
            }
        )
    program = compiled[0] or ""
    # `c[i] = measure $q`: logical wire i was read from physical qubit q.
    wires = {int(i): int(q) for i, q in re.findall(r"c\[(\d+)\]\s*=\s*measure\s*\$(\d+)", program)}
    pair_counts = collections.Counter(
        tuple(sorted((int(a), int(b))))
        for a, b in re.findall(r"^\s*cz\s*\$(\d+)\s*,\s*\$(\d+)", program, flags=re.M)
    )
    gate_counts = collections.Counter(re.findall(r"^\s*(rx|rz|cz|iswap|xy)\b", program, flags=re.M))

    details: dict[str, Any] = {
        "kind": DETAILS_KIND,
        "details_version": DETAILS_VERSION,
        "run_record": args.record.name,
        "backend": args.backend,
        "device_arn": info.arn,
        "fetched_utc": _iso(dt.datetime.now(dt.timezone.utc)),
        "task": {
            "status": md["status"],
            "action_type": md["actionMetadata"].get("actionType"),
            "program_count": md["actionMetadata"].get("programCount"),
            "executable_count": md["actionMetadata"].get("executableCount"),
            "shots_requested": md["shots"],
            "shots_successful": md.get("numSuccessfulShots"),
            "created_utc": _iso(md["createdAt"]),
            "ended_utc": _iso(md["endedAt"]),
            "created_to_ended_s": round((md["endedAt"] - md["createdAt"]).total_seconds(), 1),
        },
        "executables": executables,
        "submitted_program_openqasm": result.entries[0].program.source,
        "compiled_program_openqasm": compiled[0],
        "compiled_program_same_for_all_executables": all(c == compiled[0] for c in compiled),
        "physical_qubit_of_wire": {str(w): q for w, q in sorted(wires.items())},
        "native_gate_counts": dict(gate_counts),
        "two_qubit_gates_per_pair": {f"{a}-{b}": n for (a, b), n in sorted(pair_counts.items())},
    }
    if wires:
        device = AwsDevice(info.arn, aws_session=session)
        details["calibration"] = _calibration(device, sorted(wires.values()), sorted(pair_counts))
    if args.queue_csv:
        with args.queue_csv.open(encoding="utf-8") as f:
            details["queue_observations"] = list(csv.DictReader(f))

    text = json.dumps(details, indent=1)
    if re.search(r"(?<!\d)\d{12}(?!\d)|s3://|quantum-task/", text):
        raise SystemExit("Refusing to write: the output looks like it contains an account identifier.")
    out = args.record.with_name(args.record.stem + ".task_details.json")
    out.write_text(text + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    print(
        f"  {len(executables)} executables, {md['shots']} shots, "
        f"created {details['task']['created_utc']}, ended {details['task']['ended_utc']}"
    )
    print(f"  wires -> physical qubits: {details['physical_qubit_of_wire']}")
    print(f"  native gates: {details['native_gate_counts']}")


if __name__ == "__main__":
    main()
