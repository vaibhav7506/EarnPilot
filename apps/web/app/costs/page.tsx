import { randomUUID } from "node:crypto";
import { createApiClient } from "../../src/lib/api";
import { requireAdmin } from "../../src/lib/auth";
import { CostMonitorScreen } from "../../src/ux/dashboard-screens";

export const dynamic = "force-dynamic";

export default async function CostsPage() {
  const admin = await requireAdmin();
  const data = await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).dashboard.getDashboardCostMonitor();
  return <CostMonitorScreen data={data} admin={admin} />;
}
