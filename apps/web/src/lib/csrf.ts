import "server-only";
import { headers } from "next/headers";
import { getWebEnvironment } from "./environment";

export function isTrustedOrigin(origin: string | null, configuredBaseUrl: string): boolean {
  if (!origin) return false;
  try {
    return new URL(origin).origin === new URL(configuredBaseUrl).origin;
  } catch {
    return false;
  }
}

export async function requireSameOrigin(): Promise<void> {
  const requestHeaders = await headers();
  if (!isTrustedOrigin(requestHeaders.get("origin"), getWebEnvironment().APP_BASE_URL)) {
    throw new Error("Cross-origin state change rejected");
  }
}
