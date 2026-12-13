import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import { isRecoveryTicket, RECOVERY_COOKIE } from "@/lib/auth/recovery";
import { cookieSecret } from "@/lib/env";
import { createClient } from "@/lib/supabase/server";

export type CurrentUser = { id: string; email: string; sessionId: string };

/** The signed-in user, from a token whose signature and expiry have been verified. */
export const getUser = cache(async (): Promise<CurrentUser | null> => {
  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  const claims = data?.claims;
  if (!claims || claims.is_anonymous) return null;
  return {
    id: claims.sub,
    email: String(claims.email ?? ""),
    sessionId: String(claims.session_id ?? ""),
  };
});

/** Call in every protected page and action; the proxy alone is not the protection. */
export async function requireUser(): Promise<CurrentUser> {
  const user = await getUser();
  if (!user) redirect("/login");
  return user;
}

/** Whether this session was opened from a password reset email, recently. */
export async function canSetNewPassword(user: CurrentUser): Promise<boolean> {
  const ticket = (await cookies()).get(RECOVERY_COOKIE)?.value;
  return isRecoveryTicket(ticket, user.sessionId, cookieSecret());
}

export async function getAccessToken(): Promise<string> {
  await requireUser();
  const supabase = await createClient();
  const { data } = await supabase.auth.getSession();
  if (!data.session) redirect("/login");
  return data.session.access_token;
}
