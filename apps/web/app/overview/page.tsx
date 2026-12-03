import { randomUUID } from "node:crypto";
import { createApiClient } from "../../src/lib/api";
import { requireAdmin } from "../../src/lib/auth";
import { RealOverviewScreen } from "../../src/ux/dashboard-screens";

export const dynamic = "force-dynamic";

export default async function OverviewPage() {
  const admin = await requireAdmin();
  const data = await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).dashboard.getDashboardOverview();
  return <RealOverviewScreen data={data} admin={admin} />;
}
