# Phase 2 cost estimate

Estimate date: 2026-07-18. USD, excluding tax and unknown account-specific credits. Verify prices before production commitment.

## Idle control plane

| Component | Low-idle assumption | Estimated monthly cost |
|---|---|---:|
| Cloudflare Worker | Below 100,000 requests/day and 10 ms CPU/invocation | $0 on Free; $5 minimum if Paid is required |
| Fly FastAPI | `shared-cpu-1x`, 256 MB, Mumbai, always running | about $2.33 |
| Fly FastAPI with auto-stop | Compute stopped when idle | $0 running compute while stopped, plus rootfs at $0.15/GB-month; image GB unknown until deployed |
| Neon | ≤100 CU-hours and ≤0.5 GB in one Free project; idle scale-to-zero | $0 |
| R2 Standard | ≤10 GB-month, ≤1M Class A, ≤10M Class B | $0 |

Practical range: approximately **$0 plus unknown stopped-rootfs storage** with Fly auto-stop and all free tiers, **$2.33/month** for an always-on 256 MB Mumbai API, or **$7.33/month** if Cloudflare Workers Paid is also required. Network egress and tax are additional.

## Occasional runners

A Mumbai `shared-cpu-1x` 256 MB runner is approximately $0.0032/hour and is billed by the second. Formula: `runner_hours × $0.0032 + network egress`. Destroying each runner eliminates stopped-rootfs retention. Example workload only: 100 one-hour jobs is about $0.32 compute before egress; actual duration remains unknown.

## Sources

- [Cloudflare Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/): Free limits and $5 Paid minimum.
- [Cloudflare R2 pricing](https://developers.cloudflare.com/r2/pricing/): Standard free tier and operation prices.
- [Fly resource pricing](https://fly.io/docs/about/pricing/): regional Machine rates, $0.15/GB-month stopped rootfs, and egress.
- [Neon pricing](https://neon.com/pricing): Free allowance and $0.106/CU-hour Launch pricing.

