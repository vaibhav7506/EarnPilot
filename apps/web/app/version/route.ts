import { getWebEnvironment } from "../../src/lib/environment";
import { logJson } from "../../src/lib/logging";
import { traceIdFromRequest } from "../../src/lib/trace";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export function GET(request: Request) {
  const environment = getWebEnvironment();
  const traceId = traceIdFromRequest(request);
  logJson("INFO", "version.completed", traceId);
  return Response.json(
    { service: "web", version: environment.APP_VERSION },
    { headers: { "x-trace-id": traceId } },
  );
}
