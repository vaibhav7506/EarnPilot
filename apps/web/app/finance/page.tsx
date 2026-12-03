import { randomUUID } from "node:crypto";
import { createApiClient } from "../../src/lib/api";
import { requireAdmin } from "../../src/lib/auth";
import { FinanceWorkspaceScreen } from "../../src/ux/finance-screen";

export const dynamic = "force-dynamic";

export default async function FinancePage({
  searchParams,
}: {
  searchParams: Promise<{ month?: string }>;
}) {
  const admin = await requireAdmin();
  const query = await searchParams;
  const month = /^\d{4}-\d{2}$/.test(query.month ?? "")
    ? String(query.month)
    : new Date().toISOString().slice(0, 7);
  const client = createApiClient(randomUUID(), admin.githubUserId);
  const [analytics, policy, records, reminders] = await Promise.all([
    client.finance.getMonthlyFinanceAnalytics({ month }),
    client.finance.getFinancePolicy(),
    client.finance.listFinancialRecords({ limit: 200 }),
    client.finance.listComplianceReminders(),
  ]);
  return (
    <FinanceWorkspaceScreen
      analytics={analytics}
      policy={policy}
      records={records}
      reminders={reminders}
      admin={admin}
    />
  );
}
