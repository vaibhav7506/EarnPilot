import { createApiClient } from "../../src/lib/api";
import { logJson } from "../../src/lib/logging";
import { traceIdFromRequest } from "../../src/lib/trace";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const traceId = traceIdFromRequest(request);
  try {
    const readiness = await createApiClient(traceId).system.getReadiness();
    logJson("INFO", "readiness.completed", traceId, { api_status: readiness.status });
    return Response.json(
      { status: "ready", service: "web", api: readiness.status },
      { headers: { "x-trace-id": traceId } },
    );
  } catch {
    logJson("ERROR", "readiness.failed", traceId);
    return Response.json(
      { status: "not-ready", service: "web", api: "unavailable" },
      { status: 503, headers: { "x-trace-id": traceId } },
    );
  }
}
