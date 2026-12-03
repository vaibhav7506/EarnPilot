import { randomUUID } from "node:crypto";
import { createApiClient } from "../../src/lib/api";
import { requireAdmin } from "../../src/lib/auth";
import { LearningReportScreen } from "../../src/ux/learning-screen";

export const dynamic = "force-dynamic";

export default async function AnalyticsPage({
  searchParams,
}: {
  searchParams: Promise<{ month?: string }>;
}) {
  const admin = await requireAdmin();
  const query = await searchParams;
  const month = /^\d{4}-\d{2}$/.test(query.month ?? "")
    ? String(query.month)
    : new Date().toISOString().slice(0, 7);
  const report = await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).learning.getMonthlyLearningReport({ month });
  return <LearningReportScreen report={report} admin={admin} />;
}
