# EarnPilot

EarnPilot is a single-user, approval-gated developer opportunity copilot. It preserves evidence,
rejects impossible work deterministically, scores eligible candidates, prepares isolated review
artifacts and binds external action to explicit human approval.

It is not an automatic income generator. Estimates are never presented as earnings, unknowns
remain unknown, and the monthly report can recommend pausing or stopping. Historical scores are
immutable; proposed weight changes are bounded, simulated and never auto-applied.

Production deployment is not yet validated. R2 is not enabled on the configured
Cloudflare account, no Fly application is deployed, and the laptop-offline end-to-end
gate has not run. Local filesystem artifact storage remains development-only.

## Portfolio tour

- `/` — public architecture and safety case study;
- `/demo` — static redacted fixtures with no private data or fabricated outcomes;
- `/overview` — authenticated opportunity operations;
- `/analytics` — cohort calibration and monthly stop/pivot reporting;
- `docs/architecture/phase15-learning-loop.md` — learning architecture;
- `docs/security/phase14-threat-model.md` — trust boundaries and adversarial controls.

Engineering evidence includes generated OpenAPI contracts, strict Python/TypeScript checks,
accessibility and visual-state tests, immutable artifacts/audits, dependency audits and an
enforceable Next.js route/chunk budget.

## Prerequisites

- Node.js 22.12, 24, or 26
- pnpm 10.34.1
- Python 3.13
- uv 0.11.16
- Podman Machine in rootless mode (preferred) or a verified rootless Docker context

## Fresh-clone verification

```powershell
pnpm install --frozen-lockfile
uv sync --frozen --all-packages --all-groups
pnpm check
pnpm build
pnpm check:web-budgets
```

For local services, copy `.env.example` to the ignored `.env`, replace every
angle-bracket placeholder, then run:

```powershell
podman compose --env-file .env -f infra/docker/compose.yaml up --build
```

The web service is available on `http://localhost:3000`, and the API on
`http://localhost:8080`. See `docs/development.md` for health checks and cleanup.

## Deployment status

Phase 2 remains partially validated historically. Phase 13 adds version-controlled
deployment manifests, a production R2 adapter, Fly Machines control, scheduler/reaper,
and a hardened guest image, but the real R2/Fly/Neon/laptop-offline production drills
remain blocking. See `phase13-report.md`; this repository is not production-ready.
Phase 14/15 local hardening and portfolio polish do not remove those production blockers.
