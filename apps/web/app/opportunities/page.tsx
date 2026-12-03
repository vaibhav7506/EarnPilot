import { randomUUID } from "node:crypto";
import { createApiClient } from "../../src/lib/api";
import { requireAdmin } from "../../src/lib/auth";
import { normalizeFeedQuery } from "../../src/lib/feed-query";
import { type FeedQuery, RealOpportunitiesScreen } from "../../src/ux/dashboard-screens";

export const dynamic = "force-dynamic";

export default async function OpportunitiesPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const admin = await requireAdmin();
  const raw = await searchParams;
  const query: FeedQuery = normalizeFeedQuery(raw);
  const data = await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).dashboard.listDashboardOpportunities({
    q: query.q ?? null,
    state: query.state ?? null,
    triage: query.triage ?? null,
    freshness: query.freshness ?? null,
    sort: query.sort ?? "updated",
    order: query.order ?? "desc",
    cursor: query.cursor ?? null,
    limit: 25,
  });
  return <RealOpportunitiesScreen data={data} admin={admin} query={query} />;
}
