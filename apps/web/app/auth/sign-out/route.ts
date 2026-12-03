import { NextResponse } from "next/server";
import { clearAdminSession } from "../../../src/lib/auth";
import { getWebEnvironment } from "../../../src/lib/environment";
import { isTrustedOrigin } from "../../../src/lib/csrf";

export async function POST(request: Request) {
  const environment = getWebEnvironment();
  if (!isTrustedOrigin(request.headers.get("origin"), environment.APP_BASE_URL)) {
    return NextResponse.json({ error: "cross_origin_request" }, { status: 403 });
  }
  await clearAdminSession();
  return NextResponse.redirect(new URL("/sign-in", environment.APP_BASE_URL), 303);
}
