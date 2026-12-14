import { cookies, headers } from "next/headers";
import { getRequestConfig } from "next-intl/server";

import { getUser } from "@/lib/auth/session";
import { getProfile } from "@/lib/data";

import { isLocale, LOCALE_COOKIE, negotiateLocale, type Locale } from "./config";
import { formats, TIME_ZONE } from "./formats";

/**
 * Signed in: the profile's language, so it follows the user to every device. Otherwise the
 * last choice made in this browser, then the browser's own language.
 */
async function resolveLocale(): Promise<Locale> {
  if (await getUser()) {
    const profile = await getProfile();
    if (profile.ok && isLocale(profile.data.locale)) return profile.data.locale;
  }
  const saved = (await cookies()).get(LOCALE_COOKIE)?.value;
  if (isLocale(saved)) return saved;
  return negotiateLocale((await headers()).get("accept-language"));
}

// Runs on the server for every request, so the first HTML is already in the right language.
export default getRequestConfig(async () => {
  const locale = await resolveLocale();
  return {
    locale,
    messages: (await import(`../../messages/${locale}.json`)).default,
    formats,
    timeZone: TIME_ZONE,
  };
});
