# AWS / Braket setup for Phase 2

> **Scope.** Everything needed to make `python scripts/doctor.py` pass, so
> Phase-2 cloud-sim runs (`sv1`, `dm1`) can be issued with confidence.
> Nothing in this note costs money on its own. The first paid call is
> tracked separately in `sv1.md` (created when Phase 2 actually runs).

## 0. What gets billed in this phase

- **Cloud simulators** (`sv1`, `dm1`): \$0.075 / minute with a **3 s minimum
  per task** (observed on both paid SV1 calls; an earlier draft of this note
  said 15 s, which was wrong). There is **no** per-task fee on cloud sims.
- **Phase-2 cap**: \$1 cumulative across all calls. Spent so far: \$0.4575
  (running tally in `sv1.md`).
- Cost is `N_tasks × $0.00375` for these tiny circuits: the 3 s floor
  dominates. `qmlsurvey.catalog.estimate_task_count` predicts `N_tasks` for a
  training run and `estimate_cost_usd(..., n_tasks=...)` prices it; the runner
  does both before the confirm prompt. Both paid calls reconciled to the cent
  (`sv1.md`). Never raise the cap to make a run fit; shrink the run with
  `--n-train-subset` / `--n-test-subset` instead.

## 1. AWS account + region

- Use an existing AWS account or create one at <https://aws.amazon.com/>.
- Pick **one** active region for Phase 2. Recommended: `us-east-1` — it
  hosts both `sv1` and `dm1` and is the IonQ region (relevant later).
  - Rigetti devices (Cepheus-1-108Q) live in `us-west-1`.
  - IQM (Garnet, Emerald) and AQT Ibex-Q1 live in `eu-north-1`.
- Cloud simulators (`sv1`, `dm1`) are listed as `region="all"` in
  the catalog because Braket exposes them in every Braket-enabled region;
  pick whichever region matches your S3 bucket to avoid cross-region data
  charges.

## 2. Braket service activation

- Console → **Amazon Braket** → click through the one-time service
  activation. This writes a service-linked role
  (`AWSServiceRoleForAmazonBraket`) into IAM. No charge.
- Verify in the console that **Devices** lists `SV1`, `DM1`, etc. in the
  region you picked.

## 3. S3 results bucket

Braket writes task results to S3. Create one bucket dedicated to this
project so cleanup and cost attribution are trivial.

> **The bucket name MUST start with `amazon-braket-`.** The Braket
> service-linked role only grants S3 access to `amazon-braket-*` buckets; any
> other name is rejected at `CreateQuantumTask` with
> `ValidationException: ... does not start with 'amazon-braket-'`. Verified the
> hard way in `sv1.md` (2026-06-20).

```powershell
$bucket = "amazon-braket-qmlsurvey-<your-account-id>"
aws s3api create-bucket `
    --bucket $bucket `
    --region us-east-1
aws s3api put-public-access-block `
    --bucket $bucket `
    --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
```

(For regions other than `us-east-1`, add
`--create-bucket-configuration LocationConstraint=<region>`.)

Export the bucket name for `scripts/doctor.py` to probe:

```powershell
$env:QMLSURVEY_S3_BUCKET = $bucket
```

## 4. IAM identity

Two acceptable shapes; pick one.

### 4a. IAM user with access keys (simplest, fine for a personal account)

- IAM → Users → **Create user** → no console access needed.
- Attach the AWS-managed policy **`AmazonBraketFullAccess`** plus a
  minimal S3 policy scoped to the bucket from §3:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:ListBucket", "s3:DeleteObject"],
      "Resource": [
        "arn:aws:s3:::amazon-braket-qmlsurvey-<account-id>",
        "arn:aws:s3:::amazon-braket-qmlsurvey-<account-id>/*"
      ]
    }
  ]
}
```

- Create an access key for the user, then locally:

```powershell
aws configure  # paste access key, secret, region (us-east-1), output (json)
```

### 4b. IAM Identity Center (SSO)

If you're on an org account with SSO:

```powershell
aws configure sso
aws sso login --profile <profile>
$env:AWS_PROFILE = "<profile>"
```

The same `AmazonBraketFullAccess` + scoped S3 permissions must be on the
permission set you assume.

## 5. Verify

```powershell
$env:PYTHONNOUSERSITE = "1"
python scripts/doctor.py
```

Expected: every required check `[PASS]`, S3 either `[PASS]` (bucket env
set) or `[SKIP]` (env unset). If `Braket devices visible` returns 0,
either the region is wrong, the IAM policy is missing
`braket:SearchDevices`, or Braket isn't activated in that region.

## 6. What `doctor` does **not** check

- It never creates a Braket task → never spends money.
- It does not validate that `sv1`/`dm1` are *online* right now; that's
  surfaced in the device status string from `search_devices`. A QPU may
  be `OFFLINE` for maintenance even when permissions are fine.
- It does not verify the cost estimator. That is calibrated by comparing
  estimated vs billed in the per-device integration notes after the
  first real run.

## 7. Pre-paid-call checklist

Before invoking anything against `sv1` or `dm1`:

1. `python scripts/doctor.py` returns `OK`, with `QMLSURVEY_S3_BUCKET` set so
   the S3 probe runs (the runner sends results to that bucket). Keep it set
   for the run itself: without it the Braket SDK creates its own default
   bucket in the device's region before it submits. A rehearsal on 2026-12-19
   with every AWS write refused showed that `CreateBucket` call for IQM
   Garnet's region.
2. `--max-cost-usd` is set on every call (Phase-2 contract: \$1 cap total).
3. The cumulative spend so far in this phase is recorded in `sv1.md` and
   leaves room for this call.
4. The call uses `shots <= 1000`, a single epoch, and
   `--n-train-subset` / `--n-test-subset` unless explicitly noted otherwise.
   Dry-run the identical command on `braket.local.qubit` first and check the
   printed task count matches the estimate.
5. For QPUs: the doctor line for the device says `in-window`. Outside the
   window the task queues (and the session blocks) until the window opens.
6. The run prints a `Receipt  :` line before it submits. That file (in
   `~/.qmlsurvey/manifests` unless `--manifest-dir` or
   `QMLSURVEY_MANIFEST_DIR` says otherwise) lists each task the moment it is
   created. If the session dies while a task waits, the task still runs and
   is still billed: `braket-ledger pending <receipt>` shows its state, and
   `python scripts/fetch_task_details.py --manifest <receipt> ...` reads its
   result. A receipt holds task ARNs, which contain the account id: never
   copy one into the repository.
7. Afterwards, confirm nothing of this project's is left running:
   `search_quantum_tasks` for `CREATED` / `QUEUED` / `RUNNING` in each region.
   The account is shared with another project, so read the device and creation
   time of anything listed before concluding it is ours, and never cancel a
   task this project did not create.

## 8. Live preflight result — 2026-06-19

`python scripts/doctor.py` was run against a real account (read-only, no paid
call). All required checks `[PASS]`:

```
[PASS] boto3 import: boto3 1.42.97
[PASS] amazon-braket-sdk import: version 1.110.1
[PASS] amazon-braket-pennylane-plugin import: ok
[PASS] AWS credentials: resolved via shared-credentials-file
[PASS] AWS region: us-east-1
[PASS] Braket devices visible: 10 devices in this region
[SKIP] S3 bucket writable: skipped (set QMLSURVEY_S3_BUCKET to enable)
```

A direct `aws braket search-devices` across the three regions the catalog
targets returned the following live status — this is the authoritative
source that drove the 2026-06 catalog refresh:

| Region | Device | Provider | Status |
|--------|--------|----------|--------|
| us-east-1 | SV1 / DM1 | Amazon Braket | ONLINE |
| us-east-1 | TN1 | Amazon Braket | RETIRED (re-checked 2026-10-03; was listed ONLINE in June) |
| us-east-1 | Forte Enterprise 1 | IonQ | ONLINE |
| us-east-1 | Forte 1 | IonQ | OFFLINE in June; ONLINE on 2026-10-03 |
| us-east-1 | Aria 1 / Aria 2 / Harmony | IonQ | RETIRED |
| us-east-1 | Aquila | QuEra | ONLINE (neutral-atom; out of scope) |
| us-west-1 | Cepheus-1-108Q | Rigetti | ONLINE |
| us-west-1 | Ankaa-3 / Ankaa-2 / Aspen-* | Rigetti | RETIRED |
| eu-north-1 | Garnet / Emerald | IQM | ONLINE |
| eu-north-1 | IBEX Q1 | AQT | ONLINE |

Two integration findings worth carrying into Phase 2/3:

1. **IonQ Forte-1 was OFFLINE at snapshot time** while Forte-Enterprise-1 was
   ONLINE. If a Phase-3 IonQ run is wanted before Forte-1 returns, target
   `.../qpu/ionq/Forte-Enterprise-1` instead. QPU `OFFLINE` is a transient
   maintenance state, distinct from `RETIRED`.
2. **The S3 results bucket is not yet provisioned** (`QMLSURVEY_S3_BUCKET`
   unset → that check SKIPs). Braket QPU/cloud-sim tasks write results to S3,
   so before the first paid call create the bucket per §3 and export the var.

## 9. Re-check 2026-10-03 — devices, windows, queue

A live `search_devices` over all five Braket regions (`us-east-1`, `us-west-1`,
`us-west-2`, `eu-north-1`, `eu-west-2`) plus `AwsDevice.properties` for each
in-catalog QPU. Observed, not interpreted:

| Device | Status | API `qubitCount` | Price | Queue (Normal) | Execution windows (UTC) |
|---|---|---|---|---|---|
| Rigetti Cepheus-1-108Q | ONLINE | 107 | $0.000425/shot + $0.30/task | 0 | every day 00:00–06:59, 09:00–19:00, 21:00–23:59 |
| IQM Garnet | ONLINE | 20 | $0.00145/shot + $0.30/task | 0 | weekdays 00:00–01:29, 03:15–15:29, 17:15–23:59 |
| IQM Emerald | ONLINE | 54 | $0.0016/shot + $0.30/task | 4 | weekdays 00:00–03:29, 07:20–23:59 |
| AQT Ibex-Q1 | ONLINE | 12 | $0.0235/shot + $0.30/task | 0 | Mon 11–15, Tue/Wed/Fri 08–15 |
| IonQ Forte-1 | ONLINE | 36 | $0.08/shot + $0.30/task | 0 | daily, 30-min gap at 18:00 (14:00–20:00 Wed) |
| IonQ Forte-Enterprise-1 | ONLINE | 36 | $0.08/shot + $0.30/task | 0 | daily, gap Thu 08:00–14:00 |
| QuEra Aquila (out of scope) | ONLINE | 256 | $0.01/shot + $0.30/task | 0 | Fri 04:00 → Mon 03:59 with gaps |
| SV1 / DM1 | ONLINE | — | $0.075/min, 3 s minimum per task | — | always |
| TN1 | **RETIRED** | — | — | — | — |

Retired but still returned by the API: Ankaa-2, Ankaa-3, all Aspens, IonQ
Aria-1 / Aria-2 / Harmony, Xanadu Borealis, OQC Lucy, all D-Wave systems.

Findings:

1. **Execution windows, not queue depth, set the wait.** At 2026-10-03 ~19:30
   UTC (a Saturday) every in-catalog QPU except IonQ reported
   `is_available=False` with an empty queue. A task submitted then would sit
   until the next window. `scripts/doctor.py` now prints this per QPU, and
   `runner.run` stores a `device_snapshot` in each `RunRecord` and shows the
   in-window flag in the confirm prompt.
2. **Cepheus reports 107 qubits**, not the 108 in its name. Catalog updated.
3. **Prices unchanged** since June for every in-catalog device. The pricing
   page lists only SV1's per-minute rate; DM1 is billed the same in practice
   (see `sv1.md`), TN1 is gone.
4. **This AWS account is shared with `rydberg-playground`** (Aquila runs,
   ≈ $68.50 estimated spend to date there). Cost Explorer totals will mix the
   two projects unless filtered by device ARN or tag.

## 10. Re-check 2026-12-13 — devices, windows, queue

`AwsDevice.get_devices()` plus `AwsDevice.properties` and `queue_depth()` for
each device, at 2026-12-13 ~23:00 UTC (a Sunday). Observed, not interpreted:

| Device | Status | API `qubitCount` | Price | Queue (Normal) | Execution windows (UTC) |
|---|---|---|---|---|---|
| Rigetti Cepheus-1-108Q | ONLINE, in window | 107 | $0.000425/shot + $0.30/task | 24 | every day 00:00–01:59, 04:00–13:59, 16:00–23:59 |
| IQM Garnet | PAUSED | 20 | $0.00145/shot + $0.30/task | 4 | weekdays 00:00–01:14, 02:45–23:59 |
| IQM Emerald | PAUSED | 54 | $0.0016/shot + $0.30/task | 238 | weekdays 00:00–03:14, 05:30–23:59 |
| AQT Ibex-Q1 | PAUSED | 12 | $0.0235/shot + $0.30/task | 5 | Mon 11–15, Tue/Wed/Fri 08–15 |
| IonQ Forte-1 | **OFFLINE** | 36 | $0.08/shot + $0.30/task | 1 | daily, 30-min gap at 18:00 (14:00–20:00 Wed) |
| IonQ Forte-Enterprise-1 | ONLINE, in window | 36 | $0.08/shot + $0.30/task | 217 | daily, gap Thu 08:00–14:00 |
| QuEra Aquila (out of scope) | ONLINE, in window | 256 | $0.01/shot + $0.30/task | 165 | Fri 04:00 → Mon 03:59 with gaps |
| SV1 / DM1 | ONLINE | 34 / 17 | $0.075/min, 3 s minimum per task | 0 | always |

Per-shot and per-minute prices are `properties.service.deviceCost`. The $0.30
task fee and the 3-second simulator minimum are from the pricing page, read
the same day; that page shows a per-minute rate for SV1 only, as in October.

Findings:

1. **Nothing in `catalog.py` changed.** Prices, API qubit counts and the
   non-retired roster are the same as on 2026-10-03.
2. **Execution windows moved on three of the five in-catalog QPUs in ten
   weeks.** Cepheus's daily gaps went from 07–09 and 19–21 UTC to 02–04 and
   14–16. Garnet went from two gaps (01:29–03:15, 15:29–17:15) to one
   (01:14–02:45). Emerald's gap went from 03:29–07:20 to 03:14–05:30. AQT and
   both IonQ devices kept their windows. A window written into a plan is stale
   by the time it is used; `doctor` and `device_snapshot` read them live.
3. **`PAUSED` is a status these notes had not recorded.** Outside their
   windows the two IQM devices and AQT now report `PAUSED`; on Saturday
   2026-10-03 they reported `ONLINE` with `is_available=False`. A submitted
   task queues in both cases.
4. **IonQ Forte-1 has been OFFLINE, ONLINE and OFFLINE across the three
   snapshots** (June, October, December). Forte-Enterprise-1 was ONLINE each
   time at the same per-shot price; it now has 217 tasks queued.
5. **Queues are no longer empty.** In October every in-catalog queue was 0–4.
   Now Cepheus has 24 and Emerald 238.
6. **Program sets are still advertised and still unpriced in public.** Every
   in-catalog QPU reports `maximumExecutables=100`; SV1 and DM1 report no
   program-set action. The pricing page does not mention program sets, so the
   QPU cost model is still settled only by a billed call (ROADMAP Phase 3).
