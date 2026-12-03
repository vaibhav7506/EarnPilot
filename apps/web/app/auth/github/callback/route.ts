import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import {
  OAUTH_STATE_COOKIE,
  OAUTH_VERIFIER_COOKIE,
  setAdminSession,
} from "../../../../src/lib/auth";
import { getWebEnvironment } from "../../../../src/lib/environment";

type GitHubToken = { access_token?: string; error?: string };
type GitHubUser = { id: number; login: string; avatar_url: string };

function signInRedirect(base: string, error: string) {
  return NextResponse.redirect(new URL(`/sign-in?error=${encodeURIComponent(error)}`, base));
}

export async function GET(request: Request) {
  const environment = getWebEnvironment();
  const url = new URL(request.url);
  const code = url.searchParams.get("code");
  const state = url.searchParams.get("state");
  const store = await cookies();
  const expectedState = store.get(OAUTH_STATE_COOKIE)?.value;
  const verifier = store.get(OAUTH_VERIFIER_COOKIE)?.value;
  store.delete(OAUTH_STATE_COOKIE);
  store.delete(OAUTH_VERIFIER_COOKIE);
  if (!code || !state || !expectedState || !verifier || state !== expectedState) {
    return signInRedirect(environment.APP_BASE_URL, "invalid_oauth_state");
  }
  const tokenResponse = await fetch("https://github.com/login/oauth/access_token", {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      client_id: environment.GITHUB_APP_CLIENT_ID,
      client_secret: environment.GITHUB_APP_CLIENT_SECRET,
      code,
      redirect_uri: `${environment.APP_BASE_URL}/auth/github/callback`,
      code_verifier: verifier,
    }),
    cache: "no-store",
  });
  const token = (await tokenResponse.json()) as GitHubToken;
  if (!tokenResponse.ok || !token.access_token)
    return signInRedirect(environment.APP_BASE_URL, "token_exchange_failed");
  const userResponse = await fetch("https://api.github.com/user", {
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${token.access_token}`,
      "X-GitHub-Api-Version": "2022-11-28",
    },
    cache: "no-store",
  });
  const user = (await userResponse.json()) as GitHubUser;
  if (!userResponse.ok || String(user.id) !== environment.GITHUB_ADMIN_USER_ID)
    return signInRedirect(environment.APP_BASE_URL, "identity_not_allowed");
  const now = Date.now();
  await setAdminSession({
    githubUserId: String(user.id),
    login: user.login,
    avatarUrl: user.avatar_url,
    issuedAt: now,
    expiresAt: now + 8 * 60 * 60 * 1000,
  });
  return NextResponse.redirect(new URL("/overview", environment.APP_BASE_URL));
}
