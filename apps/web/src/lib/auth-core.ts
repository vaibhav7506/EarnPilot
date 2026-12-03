import { createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";

export type AdminSession = {
  githubUserId: string;
  login: string;
  avatarUrl: string;
  issuedAt: number;
  expiresAt: number;
};

const signature = (payload: string, secret: string) =>
  createHmac("sha256", secret).update(payload).digest("base64url");

export function createSessionValue(session: AdminSession, secret: string) {
  const payload = Buffer.from(JSON.stringify(session)).toString("base64url");
  return `${payload}.${signature(payload, secret)}`;
}

export function parseSessionValue(
  value: string,
  secret: string,
  now = Date.now(),
): AdminSession | null {
  const [payload, supplied] = value.split(".");
  if (!payload || !supplied) return null;
  const expected = signature(payload, secret);
  const left = Buffer.from(supplied);
  const right = Buffer.from(expected);
  if (left.length !== right.length || !timingSafeEqual(left, right)) return null;
  try {
    const session = JSON.parse(Buffer.from(payload, "base64url").toString()) as AdminSession;
    if (
      !Number.isSafeInteger(session.issuedAt) ||
      !Number.isSafeInteger(session.expiresAt) ||
      session.issuedAt > now + 60_000 ||
      session.expiresAt <= now ||
      session.expiresAt - session.issuedAt > 8 * 60 * 60 * 1000 ||
      !/^\d+$/.test(session.githubUserId)
    )
      return null;
    return session;
  } catch {
    return null;
  }
}

export const newOAuthState = () => randomBytes(32).toString("base64url");
export const newCodeVerifier = () => randomBytes(48).toString("base64url");
export const codeChallenge = (verifier: string) =>
  createHash("sha256").update(verifier).digest("base64url");
