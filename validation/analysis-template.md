# Phase 1 analysis template

Analysis date: `YYYY-MM-DD`  
Analyst: `unknown`  
Skill profile/version: `unknown`

Use only the latest deduplicated row per `record_id`. Exclude `unknown` from a metric's denominator and report the excluded count beside every result.

| Metric | Definition | Result |
|---|---|---|
| Total reviewed | Count of unique records with `last_verified_at` | TBD |
| Currently open | `status=open` and recently re-verified | TBD |
| Skill-matched | `skill_match_1_to_5 >= 4` | TBD |
| Realistically attemptable | open, `would_attempt=true`, not claimed, eligible, with acceptable clarity/effort | TBD |
| Already-claimed percentage | explicit `already_claimed=true` / records where claim state is verified | TBD |
| Median reward | Median numeric reward, grouped by currency; INR only where sourced conversion exists | TBD |
| Median estimated effort | Median `estimated_hours_likely` | TBD |
| Median estimated gross hourly rate | Median of INR reward estimate / likely hours, row-wise | TBD |
| Verifiable payout evidence | Rows with primary reward evidence and `payment_confidence_1_to_5 >= 4` / reviewed | TBD |

## Distributions

- Stack: split semicolon values, count each record once per stack, and show unknown separately.
- Rejection reasons: count `rejection_reason` for `would_attempt=false`; do not infer reasons.
- Opportunity age: analysis timestamp minus `issue_created_at`; report median and bands 0–7, 8–30, 31–90, 91–180, >180 days.
- Maintainer recency: analysis timestamp minus `maintainer_last_active_at`; report median and the same bands. Do not substitute issue update time for maintainer activity.

## Manual attempt outcomes

| record_id | re-verified_at | attempt_started_at | attempt_url | outcome evidence | actual outcome | payout | human hours |
|---|---|---|---|---|---|---|---|
| TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |

## Gate decision

- [ ] At least 30 reviewed
- [ ] At least 8–10 genuinely skill matched
- [ ] At least 3 realistically attemptable
- [ ] User manually attempted a subset
- [ ] At least one meaningful outcome
- [ ] User explicitly approved the gate

Decision: **NOT YET EVALUATED**. Only the user may confirm passage. If evidence fails, document which threshold failed, why, and a stop/pivot recommendation without creating Phase 2 code.
