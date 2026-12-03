# Runtime boundaries

- Web calls only FastAPI through the generated client.
- API owns database schema and migrations.
- Worker has no queue consumer or job execution in Phase 3.
- Local containers run rootless with no host daemon socket in guests.
- Production runner work is deferred with Fly Machine validation.
- R2 and Fly infrastructure remain isolated and unavailable.

These boundaries make foundation work reversible while preventing deferred provider
assumptions from becoming silent production behavior.
