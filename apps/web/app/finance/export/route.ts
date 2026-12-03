import { randomUUID } from "node:crypto";
import { createApiClient } from "../../../src/lib/api";
import { requireAdmin } from "../../../src/lib/auth";

export async function GET(request: Request) {
  const admin = await requireAdmin();
  const month = new URL(request.url).searchParams.get("month") ?? "";
  if (!/^\d{4}-\d{2}$/.test(month)) {
    return Response.json({ error: "month must use YYYY-MM" }, { status: 422 });
  }
  const content = await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).finance.exportAccountantCsv({ month });
  return new Response(String(content), {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="earnpilot-${month}.csv"`,
      "Cache-Control": "private, no-store",
    },
  });
}
