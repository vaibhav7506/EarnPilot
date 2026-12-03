# OpenAPI client boundary

FastAPI exports `services/api/openapi.json` deterministically. The pinned generator
owns `packages/openapi-client/src/generated`. The web app imports
`EarnPilotApiClient`; direct web-to-FastAPI `fetch` calls are prohibited.

```powershell
pnpm generate
pnpm check:generated
```

The drift check independently regenerates into a temporary directory and compares
the complete file list and bytes. Schema and client changes must be reviewed together.
