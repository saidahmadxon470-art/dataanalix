import "server-only";

import { createHmac, timingSafeEqual } from "node:crypto";

/**
 * A new password may be set only by a session that was opened from a password reset email.
 * The access token cannot say that (sign-up and reset links are both recorded as "otp"),
 * so the server issues a short-lived ticket, signed and bound to that one session.
 */
export const RECOVERY_COOKIE = "dataanalix-recovery";
export const RECOVERY_WINDOW_SECONDS = 15 * 60;

const sign = (sessionId: string, expires: number, secret: string) =>
  createHmac("sha256", secret).update(`recovery.${sessionId}.${expires}`).digest("base64url");

export function createRecoveryTicket(sessionId: string, secret: string, now = Date.now() / 1000) {
  const expires = Math.floor(now) + RECOVERY_WINDOW_SECONDS;
  return `${expires}.${sign(sessionId, expires, secret)}`;
}

export function isRecoveryTicket(
  ticket: string | undefined,
  sessionId: string,
  secret: string,
  now = Date.now() / 1000,
): boolean {
  const [expiresText, signature] = (ticket ?? "").split(".");
  const expires = Number(expiresText);
  if (!sessionId || !signature || !Number.isInteger(expires) || expires < now) return false;
  const expected = Buffer.from(sign(sessionId, expires, secret));
  const actual = Buffer.from(signature);
  return expected.length === actual.length && timingSafeEqual(expected, actual);
}
