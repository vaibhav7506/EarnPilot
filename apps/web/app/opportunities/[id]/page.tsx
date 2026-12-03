import { randomUUID } from "node:crypto";
import { createApiClient } from "../../../src/lib/api";
import { requireAdmin } from "../../../src/lib/auth";
import { RealOpportunityDetailScreen } from "../../../src/ux/dashboard-screens";

export const dynamic = "force-dynamic";

export default async function OpportunityDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const admin = await requireAdmin();
  const { id } = await params;
  const data = await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).dashboard.getDashboardOpportunity({ opportunityId: id });
  return <RealOpportunityDetailScreen data={data} admin={admin} />;
}
