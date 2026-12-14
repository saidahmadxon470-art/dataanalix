import "server-only";

import { cookies } from "next/headers";

import { getUser } from "@/lib/auth/session";
import { createClient } from "@/lib/supabase/server";

import { LOCALE_COOKIE, type Locale } from "./config";

/** Only from Server Actions (Server Components cannot write cookies). */
export async function rememberLocale(locale: Locale) {
  (await cookies()).set(LOCALE_COOKIE, locale, {
    path: "/",
    sameSite: "lax",
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    maxAge: 60 * 60 * 24 * 365,
  });
}

/**
 * The cookie, and for a signed-in user the account's metadata, which the email templates
 * read. The profile itself is saved through the API by the caller.
 */
export async function applyLocale(locale: Locale) {
  await rememberLocale(locale);
  if (await getUser()) {
    const supabase = await createClient();
    // Metadata only chooses the language of emails; nothing is authorised by it.
    await supabase.auth.updateUser({ data: { locale } });
  }
}
