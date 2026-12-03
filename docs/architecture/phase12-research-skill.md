# Phase 12 read-only research skill

## Purpose

Phase 12 proves that EarnPilot can host a second skill without changing the bounty discovery,
normalization, eligibility, scoring, or execution implementations. Research is registered as
`research.public-web.v1` and implements the shared lifecycle:

```text
discover → normalize → checkEligibility → score → plan → execute → track
```

The generic lifecycle runner requires every stage and writes one append-only audit event per
completed stage. Research uses the existing `skill_runs`, Postgres jobs, `execution_runs`,
`cost_logs`, artifacts, storage adapter, and audit events. The shared `execution_runs.opportunity_id`
is nullable so a research run does not create a fake bounty opportunity.

## Read-only boundary

The research API accepts a question and one to twenty explicit public HTTP(S) source URLs. This is
the configured discovery input; Phase 12 does not introduce a search-engine or scraping service.

The retriever performs only HTTP `GET`. It rejects URL credentials, non-HTTP schemes, non-standard
ports, and hostnames resolving to private or otherwise non-public addresses. It revalidates
redirects and final URLs, accepts only bounded text formats, and refuses HTTP 401/403 and common
sign-in-wall responses. It never fills forms, posts content, creates accounts, or bypasses access
controls.

No retrieved text is treated as an instruction. Model prompts restrict synthesis to supplied
immutable evidence.

## Evidence, ranking, and citations

Each retrieval records canonical URL, publisher host, title, retrieval timestamp, HTTP status,
media type, extracted text, and SHA-256 content hash. Evidence content is immutable;
credibility/relevance rankings can be populated once and cannot be rewritten.

Credibility uses transparent signals such as HTTPS, institutional domains, and documentation or
research hostnames. Relevance is question-term coverage. Both retain ranking reasons. These scores
order evidence; they do not assert truth.

Every non-inference report claim must reference known immutable source IDs. Inference claims must
be explicitly labelled `inference`. The schema separately requires conflicts, uncertainties,
limitations, and inferences.

## Plan, execution, and artifact

The plan records the question, fixed subquestions, source strategy, evidence standard, ranked
source IDs, and read-only constraints. Execution uses Gemini primary and Groq fallback through the
existing provider interface. Schema-invalid output cannot enter the report.

Tracking stores `earnpilot.research-report.v1` JSON through the existing artifact storage
interface. It includes the plan, report, citation mapping, source URLs/timestamps/hashes/rankings,
retrieval failures, limitations, and `external_writes: false`.

The artifact uses the same immutable hash/size verification and authenticated download route as
other internal artifacts. Development uses the development-only filesystem adapter;
non-development continues to fail closed unless R2 is configured.

## Cost accounting

Every retrieval attempt logs provider/service, operation, request/byte usage, duration, pricing
basis, estimated USD cost, status, and error. Direct public retrieval is recorded as zero-cost, not
omitted.

Every model attempt—including malformed primary output before fallback—logs provider, exact model,
input/output/cached tokens, duration, pricing evidence, estimated USD cost, status, and fallback
reason. The same spend is also represented in canonical `cost_logs`.

## API and worker

```text
POST /api/v1/research/tasks
GET  /api/v1/research/tasks/{task_id}
```

The create route only queues read-only work. Execute at most one job with:

```powershell
uv run --package earnpilot-worker python -m worker.main --once-research
```

`GEMINI_API_KEY` and `GROQ_API_KEY` must be configured locally for a real run. They are not accepted
by the research API, stored in research records, returned in responses, or included in artifacts.

## Isolation proof

Phase 12 adds the shared lifecycle package and isolated `app.research` package. It does not modify
`app.sources.discovery`, `app.scoring.eligibility`, `app.scoring.service`, the opportunity state
machine, or the bounty sandbox. Regression tests assert that a complete research run creates no
`opportunities` row.
