# ADR 0002: Separate Cloudflare web and Fly API runtimes

- Status: Accepted for Phase 2
- Date: 2026-07-18

## Decision

Next.js 15 runs through the OpenNext adapter on Cloudflare Workers. FastAPI runs as an OCI container on Fly.io. The only web-to-API integration is HTTPS using generated OpenAPI TypeScript code.

## Evidence and consequences

Local `workerd` integration proved dynamic SSR, a generated-client call, and a Cloudflare environment binding. The deployed Worker health route also passed. Remote Worker-to-Fly communication remains pending Fly authentication.

Runtime separation avoids forcing Python and long-lived database connections into an edge runtime, at the cost of cross-provider latency and two deployment surfaces. The Cloudflare [Next.js guide](https://developers.cloudflare.com/workers/framework-guides/web-apps/nextjs/) identifies OpenNext as the supported Workers path.

