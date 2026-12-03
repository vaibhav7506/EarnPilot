import { randomUUID } from "node:crypto";
import { createApiClient } from "../../src/lib/api";
import { requireAdmin } from "../../src/lib/auth";
import { SourceHealthScreen } from "../../src/ux/dashboard-screens";

export const dynamic = "force-dynamic";

export default async function SourceHealthPage() {
  const admin = await requireAdmin();
  const data = await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).sources.getGithubSourceStatus();
  return <SourceHealthScreen data={data} admin={admin} />;
}
