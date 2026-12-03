import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import {
  codeChallenge,
  newCodeVerifier,
  newOAuthState,
  OAUTH_STATE_COOKIE,
  OAUTH_VERIFIER_COOKIE,
} from "../../../src/lib/auth";
import { getWebEnvironment } from "../../../src/lib/environment";

export async function GET() {
  const environment = getWebEnvironment();
  const state = newOAuthState();
  const verifier = newCodeVerifier();
  const secure = environment.APP_ENV !== "development";
  const store = await cookies();
  const cookieOptions = {
    httpOnly: true,
    secure,
    sameSite: "lax" as const,
    path: "/",
    maxAge: 600,
  };
  store.set(OAUTH_STATE_COOKIE, state, cookieOptions);
  store.set(OAUTH_VERIFIER_COOKIE, verifier, cookieOptions);
  const authorize = new URL("https://github.com/login/oauth/authorize");
  authorize.searchParams.set("client_id", environment.GITHUB_APP_CLIENT_ID);
  authorize.searchParams.set("redirect_uri", `${environment.APP_BASE_URL}/auth/github/callback`);
  authorize.searchParams.set("state", state);
  authorize.searchParams.set("code_challenge", codeChallenge(verifier));
  authorize.searchParams.set("code_challenge_method", "S256");
  authorize.searchParams.set("allow_signup", "false");
  return NextResponse.redirect(authorize);
}
