# R2 artifact round-trip spike

Requires an R2-enabled Cloudflare account and a disposable development bucket.

```powershell
npx wrangler r2 bucket create earnpilot-phase2-artifacts-dev
powershell -ExecutionPolicy Bypass -File roundtrip.ps1 -Bucket earnpilot-phase2-artifacts-dev
npx wrangler r2 bucket delete earnpilot-phase2-artifacts-dev
```

The script uploads a harmless tracked text file, downloads it, verifies SHA-256 equality, and deletes the remote object. Bucket deletion is a separate explicit cleanup step.

