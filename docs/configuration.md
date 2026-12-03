# Runtime configuration

Configuration is read from process environment variables and validated at runtime.
Source code does not load credential files. `.env` is a local Compose convenience and
is ignored; `.env.example` contains placeholders only.

| Variable | Consumers | Rule |
|---|---|---|
| `APP_ENV` | web, API, worker | `development`, `test`, `staging`, or `production` |
| `APP_VERSION` | web, API, worker | Required non-empty version identifier |
| `LOG_LEVEL` | web, API, worker | Structured-log threshold |
| `API_BASE_URL` | web | Required absolute FastAPI base URL |
| `DATABASE_URL` | API | PostgreSQL/Psycopg URL; TLS and channel binding required outside development |
| `ARTIFACT_STORAGE_PROVIDER` | API, worker | `filesystem` only in development; `r2` everywhere else |
| `ARTIFACT_LOCAL_ROOT` | API, worker | Required only for development filesystem storage |
| `R2_ACCOUNT_ID` | API | Required outside development; deferred integration |
| `R2_BUCKET` | API | Required outside development; deferred integration |
| `R2_ACCESS_KEY_ID` | API | Secret; required outside development; never commit |
| `R2_SECRET_ACCESS_KEY` | API | Secret; required outside development; never commit |
| `POSTGRES_*` | local Compose | Local database initialization only |

The R2 configuration contract does not imply validation or readiness. The production
factory deliberately raises until the deferred Phase 2 R2 round trip passes.
