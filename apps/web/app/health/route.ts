import { logJson } from "../../src/lib/logging";
import { traceIdFromRequest } from "../../src/lib/trace";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export function GET(request: Request) {
  const traceId = traceIdFromRequest(request);
  logJson("INFO", "health.completed", traceId);
  return Response.json({ status: "ok", service: "web" }, { headers: { "x-trace-id": traceId } });
}
