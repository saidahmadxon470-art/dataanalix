import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { createClient } from "@/lib/supabase/server";

/** Telegram accounts have no email. */
export type CurrentUser = { id: string; email: string | null };

/** The signed-in user, from a token whose signature and expiry have been verified. */
export const getUser = cache(async (): Promise<CurrentUser | null> => {
  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  const claims = data?.claims;
  if (!claims || claims.is_anonymous) return null;
  return { id: claims.sub, email: claims.email || null };
});

/** Call in every protected page and action; the proxy alone is not the protection. */
export async function requireUser(): Promise<CurrentUser> {
  const user = await getUser();
  if (!user) redirect("/login");
  return user;
}

export async function getAccessToken(): Promise<string> {
  await requireUser();
  const supabase = await createClient();
  const { data } = await supabase.auth.getSession();
  if (!data.session) redirect("/login");
  return data.session.access_token;
}
