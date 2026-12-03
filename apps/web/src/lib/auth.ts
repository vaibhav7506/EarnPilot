import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { createSessionValue, parseSessionValue, type AdminSession } from "./auth-core";
export { codeChallenge, newCodeVerifier, newOAuthState, type AdminSession } from "./auth-core";
import { getWebEnvironment } from "./environment";

const SESSION_COOKIE = "earnpilot_admin";
export const OAUTH_STATE_COOKIE = "earnpilot_oauth_state";
export const OAUTH_VERIFIER_COOKIE = "earnpilot_oauth_verifier";

export async function getAdminSession() {
  const environment = getWebEnvironment();
  const value = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!value) return null;
  const session = parseSessionValue(value, environment.AUTH_SESSION_SECRET);
  return session?.githubUserId === environment.GITHUB_ADMIN_USER_ID ? session : null;
}

export async function requireAdmin() {
  const session = await getAdminSession();
  if (!session) redirect("/sign-in");
  return session;
}

export async function setAdminSession(session: AdminSession) {
  const environment = getWebEnvironment();
  (await cookies()).set(
    SESSION_COOKIE,
    createSessionValue(session, environment.AUTH_SESSION_SECRET),
    {
      httpOnly: true,
      secure: environment.APP_ENV !== "development",
      sameSite: "lax",
      path: "/",
      maxAge: 8 * 60 * 60,
    },
  );
}

export async function clearAdminSession() {
  (await cookies()).delete(SESSION_COOKIE);
}
