import { getRequestConfig } from "next-intl/server";

import { getUser } from "@/lib/auth/session";
import { getProfile } from "@/lib/data";

import { isLocale, type Locale } from "./config";
import { formats, TIME_ZONE } from "./formats";
import { browserLocale } from "./preference";

/**
 * Signed in: the profile's language, so it follows the user to every device. Otherwise the
 * last choice made in this browser, then the browser's own language.
 */
async function resolveLocale(): Promise<Locale> {
  if (await getUser()) {
    const profile = await getProfile();
    if (profile.ok && isLocale(profile.data.locale)) return profile.data.locale;
  }
  return browserLocale();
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
