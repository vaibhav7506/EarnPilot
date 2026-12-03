# Phase 11 outcomes, finance, and compliance records

## Boundary

EarnPilot records economic facts, evidence references, configurable planning estimates, and
accountant-review reminders. It does not determine tax liability, GST registration, LUT
applicability, FEMA compliance, or required forms. It does not file returns or submit information
to government portals.

Incoming bounty payments are represented as income/payment facts. LRS and outward-remittance forms
are intentionally not modeled as requirements for incoming income. Only a qualified Indian CA can
confirm the administrator's obligations.

The only compliance review states are:

- `unreviewed`
- `review requested`
- `CA confirmed`
- `not applicable per recorded advice`

The final two states require a non-empty recorded advice reference.

## Outcome collection

Manual observations, signed GitHub webhooks, and read-only GitHub REST polling all call the same
idempotent outcome service. Each observation stores its canonical payload hash and creates an
append-only outcome, observation, and opportunity audit entry. State transitions remain subject to
the canonical Phase 5 transition graph.

Webhook requests require `X-Hub-Signature-256` using the locally configured
`GITHUB_WEBHOOK_SECRET`. Delivery IDs are idempotency keys. Unsupported or unrelated events are
acknowledged without changing state.

Polling is a fallback for executed GitHub pull-request actions. It uses only the official public
`GET /repos/{owner}/{repository}/pulls/{number}` API and the existing Postgres lease/retry/dead-letter
job foundation:

```powershell
uv run --package earnpilot-worker python -m worker.main --schedule-outcomes
uv run --package earnpilot-worker python -m worker.main --once-outcome
```

These commands perform no GitHub writes.

## Financial evidence

A financial record captures payer, platform, country, contract and invoice references; gross
original-currency amount; platform, processing, and bank fees; FX rate source/date; expected and
credited INR; payment status; tax-provision estimate; remittance advice; purpose code when known;
accountant notes; and supporting-document SHA-256 hashes.

Paid and partially paid records fail closed unless INR credited and credit date are present. A
non-INR paid record additionally requires an FX rate, FX source, FX date, and at least one immutable
supporting-document hash. Unknown optional values remain null and render as `Unknown`.

Supporting-document records are immutable in the ORM and PostgreSQL. The application stores
artifact/reference metadata and hashes, not secrets.

## Monthly calculations

For a selected `YYYY-MM` period:

- confirmed revenue is INR actually credited for paid/partially paid records;
- pending revenue includes only recorded INR expectations, with a separate unknown counter;
- direct costs combine financial-record fees and INR cost logs;
- foreign cost logs without conversion are excluded and counted explicitly;
- allocated infrastructure is a configurable monthly planning input;
- tax provision uses the configured planning percentage or recorded per-payment estimates;
- net profit estimate is confirmed revenue minus direct costs, allocated infrastructure, and the
  planning tax provision;
- effective hourly rate is the net estimate divided by recorded human hours;
- conversion rate compares distinct submitted opportunities with distinct paid opportunities;
- cost per paid opportunity divides direct plus allocated costs by distinct paid opportunities.

Every tax figure is labeled as an estimate and `legal_determination` is always `false`.

## Accountant exports

`GET /api/v1/finance/accountant-export/{month}.csv` returns an authenticated CSV containing the
factual payment fields and supporting-document hashes. The authenticated `/finance` page is
print-styled for browser “Save as PDF”; neither export submits data externally.

## Configuration

`FinancePolicy` versions the planning tax percentage, monthly infrastructure allocation, reminder
intervals, and recorded advice status/reference. Updating a policy or reminder creates a factual
`ComplianceRecord`; it does not create legal certainty.

The seven reminder categories are invoice completeness, payment evidence, foreign-currency
conversion records, annual turnover review, CA-directed GST/LUT review, export-proceeds
documentation, and quarterly/annual accountant review.
