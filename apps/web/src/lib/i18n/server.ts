import "server-only";

import { cookies } from "next/headers";

import { dictionaries, isLocale, type Locale } from "./dictionaries";

const COOKIE = "dataanalix-locale";

export async function getLocale(): Promise<Locale> {
  const value = (await cookies()).get(COOKIE)?.value;
  return isLocale(value) ? value : "uz";
}

export const getDictionary = async () => dictionaries[await getLocale()];

/** Only from Server Actions (Server Components cannot write cookies). */
export async function saveLocale(locale: unknown) {
  if (!isLocale(locale)) return;
  (await cookies()).set(COOKIE, locale, {
    path: "/",
    sameSite: "lax",
    httpOnly: true,
    maxAge: 60 * 60 * 24 * 365,
  });
}
