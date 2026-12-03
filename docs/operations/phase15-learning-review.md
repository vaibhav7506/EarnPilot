# Monthly learning review runbook

1. Reconcile outcomes, credited payments, FX evidence, direct costs and human-time logs.
2. Open `/analytics?month=YYYY-MM`; record the input hash and rule version.
3. Treat unknown acceptance, payout, hourly rate or cost share as missing evidence, not zero.
4. Review cohorts only when their displayed samples are meaningful.
5. Treat a proposal as a hypothesis. Check its sample, simulation, uncertainty, overfitting risk
   and bounded adjustment.
6. If approved for an experiment, create a separate rubric version with success criteria and a
   rollback path. Never mutate historical runs.
7. Prefer `PAUSE` or `STOP` when continued spending is unsupported.

Rollback disables the experimental rubric for future jobs and restores `phase7-v1`. Historical
scores need no data rollback.

`/demo` is public, static and fixture-only. It must not call authenticated APIs or include values
that resemble private earnings.

