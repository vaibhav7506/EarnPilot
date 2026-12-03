# Phase 7 eligibility, scoring and cost accounting

## Boundaries

FastAPI remains the only database owner. Discovery snapshots are immutable scoring inputs. The
web application receives only read-only eligibility, score and cost views through the generated
OpenAPI client. Phase 7 performs no repository execution, submission, approval or external write.

## Decision flow

1. Load the latest immutable source snapshot and administrator-owned eligibility policy.
2. Evaluate every deterministic rule as `PROVEN_REJECT`, `PASS` or `UNKNOWN`.
3. Persist the decision, facts, evidence paths, snapshot hash and policy hash.
4. Stop before provider construction when any deterministic exclusion is proven.
5. Hash the ordered snapshot set, policy and rubric version for eligible input.
6. Reserve budget, call Gemini, validate strict JSON, and retry within the configured limit.
7. Use Groq only after logged Gemini failure or malformed output.
8. Persist a scorecard only after schema and evidence-ID validation succeeds.
9. Record every request/retry and transition to `SCORED` through the audited state machine.

Unknown evidence never becomes a negative fact. It remains visible to scoring and must be
reflected in uncertainty and risk flags.

## Rubric

| Dimension | Maximum |
| --- | ---: |
| Skill and stack match | 20 |
| Task clarity | 15 |
| Competition and claim status | 20 |
| Estimated payout | 15 |
| Estimated effort | 15 |
| Maintainer responsiveness | 10 |
| Payment confidence | 5 |

The server calculates the total. Model output cannot supply or override it. Expected value is
always stored as an estimate, never as earned or confirmed income.

## Providers and pricing

- Primary: `gemini-2.5-flash`, strict structured JSON.
- Fallback: `openai/gpt-oss-20b` on Groq, strict JSON Schema mode.
- Pricing is captured in immutable rows for input, cached input and output.
- Cost uses uncached input, cached input and output token counts independently.

Current source references:

- <https://ai.google.dev/gemini-api/docs/structured-output>
- <https://ai.google.dev/gemini-api/docs/pricing>
- <https://console.groq.com/docs/structured-outputs>
- <https://console.groq.com/docs/prompt-caching>
- <https://groq.com/pricing>

## Local secrets

Put `GEMINI_API_KEY` and `GROQ_API_KEY` only in the root `.env` or invoking process environment.
The committed `.env.example` contains placeholders. Provider credentials load only when a real
scoring invocation is explicitly constructed; they are not part of API responses, prompts,
request logs or error text.

## Budgets

The durable policy contains per-call, per-opportunity, daily and monthly USD limits plus token
reservation ceilings and retry count. A PostgreSQL row lock serializes budget reservations.
Budget exhaustion is recorded before provider invocation and has zero tokens and zero cost.
