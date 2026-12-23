# Integration notes

The findings across all of these are in [`../findings.md`](../findings.md).

| note | what it covers |
|---|---|
| `local-sims.md` | `default.qubit`, `lightning.qubit`, `braket.local.qubit`: the free runs and the library friction |
| `aws-setup.md` | account, bucket, IAM, the checklist before a paid call, device snapshots |
| `sv1.md`, `dm1.md` | the cloud simulators: three paid calls and one |
| `rigetti_cepheus.md` | two forward passes on Rigetti Cepheus-1-108Q |
| `iqm_garnet.md` | the same two forward passes on IQM Garnet |
| `training-on-qpu.md` | one gradient on each of the two QPUs |

One markdown file per backend. Capture: setup steps, gotchas, quirks,
unexpected errors, observed wall-times. This is half the point of the survey.

Suggested template per file:

```
# <backend name>

## Setup
- Plugin / package versions
- AWS / region prerequisites

## Run command
- Exact `qmlsurvey ...` invocation used

## Observations
- Wall time per epoch
- Cost actually billed vs. estimate
- Any errors and how they were resolved
- Anything weird about gradients / shot noise / queue times
```
