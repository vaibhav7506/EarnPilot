import { randomUUID } from "node:crypto";
import { createApiClient } from "../../src/lib/api";
import { requireAdmin } from "../../src/lib/auth";
import { RealSettingsScreen } from "../../src/ux/dashboard-screens";

export const dynamic = "force-dynamic";

export default async function SettingsPage() {
  const admin = await requireAdmin();
  const data = await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).dashboard.getDashboardSettings();
  return <RealSettingsScreen data={data} admin={admin} />;
}
