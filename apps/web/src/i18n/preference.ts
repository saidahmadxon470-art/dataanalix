import "server-only";

import { cookies, headers } from "next/headers";

import { isLocale, LOCALE_COOKIE, negotiateLocale, type Locale } from "./config";

/** The last choice made in this browser, else the browser's own language. */
export async function browserLocale(): Promise<Locale> {
  const saved = (await cookies()).get(LOCALE_COOKIE)?.value;
  return isLocale(saved) ? saved : negotiateLocale((await headers()).get("accept-language"));
}

/** Only from Server Actions and route handlers (Server Components cannot write cookies). */
export async function rememberLocale(locale: Locale) {
  (await cookies()).set(LOCALE_COOKIE, locale, {
    path: "/",
    sameSite: "lax",
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    maxAge: 60 * 60 * 24 * 365,
  });
}
