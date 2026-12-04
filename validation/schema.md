# Opportunity validation schema

`opportunities.csv` is the Phase 1 system of record. UTF-8 and RFC 4180 quoting are required. Timestamps use UTC ISO 8601 (`YYYY-MM-DDTHH:MM:SSZ`). Multi-values use semicolons.

## Missing and state values

- `unknown`: not stated or not assessed; never means zero.
- `unverified`: a verifiable assertion has not yet been checked.
- `false`: explicitly checked and false.
- `closed`: the source is closed.
- `stale`: open but judged inactive using documented human review.
- `claimed`: explicitly claimed even if no platform assignee exists.

Do not use blank cells. Boolean-like fields accept `true`, `false`, `unverified`, or `unknown`. Outcome fields remain `unknown` until the user supplies evidence.

## Field groups

- Identity/evidence: `record_id` through `reward_evidence_url`. `record_id` is stable and prevents duplicates; the opportunity URL is the primary source.
- Classification: `technology_stack`, `required_skills`, `deadline`, `status`.
- Competition: `already_claimed`, `assigned_to`, `existing_pr_count`, `existing_pr_urls`.
- Source timing: `issue_created_at`, `issue_updated_at`, `maintainer_last_active_at`.
- Human scores: clarity, skill match, competition, responsiveness, and payment confidence are integers 1 (worst) through 5 (best), or `unknown`. Script-produced clarity is a triage heuristic based only on description length and must be human-reviewed.
- Effort: low/likely/high hours are positive decimals satisfying low ≤ likely ≤ high, or all `unknown`.
- Eligibility/decision: `platform_eligibility_verified`, `payout_method`, `would_attempt`, `rejection_reason`.
- Actuals: attempt and outcome fields are written only from user-supplied evidence. Original payout includes amount and currency, for example `250 USD`.

`reward_inr_estimate` and `actual_payout_inr` require a dated exchange-rate source recorded in `notes`; otherwise use `unknown`.
