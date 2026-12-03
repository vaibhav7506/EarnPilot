import "server-only";
import { createHmac } from "node:crypto";
import { EarnPilotApiClient } from "@earnpilot/openapi-client";
import { getWebEnvironment } from "./environment";

export function createApiClient(traceId: string, adminId?: string): EarnPilotApiClient {
  const environment = getWebEnvironment();
  return new EarnPilotApiClient({
    BASE: environment.API_BASE_URL,
    HEADERS: async () => {
      const headers: Record<string, string> = { "x-trace-id": traceId };
      if (adminId) {
        const timestamp = Math.floor(Date.now() / 1000).toString();
        headers["x-admin-id"] = adminId;
        headers["x-auth-timestamp"] = timestamp;
        headers["x-auth-signature"] = createHmac("sha256", environment.API_AUTH_SECRET)
          .update(`${adminId}:${timestamp}`)
          .digest("hex");
      }
      return headers;
    },
    WITH_CREDENTIALS: false,
  });
}
