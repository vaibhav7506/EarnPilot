# Manual collection guide

## Scope and safety

Use public pages and official public APIs only. Never log in for collection, scrape gated pages, contact maintainers, claim work, post comments, or submit changes. A label or listing is discovery evidence, not proof of payment or availability.

## Workflow

1. Run the helper to create a discovery snapshot. It queries GitHub's official public Search Issues API for open issues labelled `bounty` and keeps the raw response in `evidence/`.
2. Open every `opportunity_url`. Confirm it is the same issue, still open, not a duplicate, and genuinely describes paid work. Update `last_verified_at`.
3. Follow only public links explicitly present in the issue to verify reward, deadline, eligibility, payout method, and claim rules. Put the closest primary evidence URL in `reward_evidence_url` and preserve unknowns.
4. Check assignees, issue discussion, linked development, and public PR search. Record explicit claims separately from GitHub assignment. Set PR counts only after checking; otherwise retain `unknown`.
5. Assess clarity and effort from the described acceptance criteria. Score skill match only after the user supplies a skill profile. Record a concrete rejection reason for every `would_attempt=false`.
6. Before any attempt, re-open and re-verify the shortlisted item. The user alone chooses and performs attempts. Record actuals only from user evidence.

## Suggested rejection vocabulary

`not_paid`, `reward_unverified`, `already_claimed`, `high_competition`, `skill_mismatch`, `unclear_scope`, `stale`, `closed`, `ineligible`, `effort_too_high`, `deadline_too_close`, `security_risk`, or a short specific reason.

## Helper command

From the repository root:

```powershell
python validation/scripts/collect_github.py --limit 30
```

The command needs public network access, uses no token, performs no writes outside `validation/`, and makes no external write request. Re-running it replaces the local snapshot; preserve reviewed versions in source control if desired.
