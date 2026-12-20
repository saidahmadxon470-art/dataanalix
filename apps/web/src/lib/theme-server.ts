import "server-only";

import { cookies } from "next/headers";

import { getUser } from "@/lib/auth/session";
import { getProfile } from "@/lib/data";
import { DEFAULT_THEME, isTheme, THEME_COOKIE, type Theme } from "@/lib/theme";

/**
 * Signed in: the profile's theme, so it follows the user to every device. Otherwise the last
 * choice made in this browser (login and sign-up pages), else the device's own setting.
 */
export async function resolveTheme(): Promise<Theme> {
  if (await getUser()) {
    const profile = await getProfile();
    if (profile.ok && isTheme(profile.data.theme)) return profile.data.theme;
  }
  const saved = (await cookies()).get(THEME_COOKIE)?.value;
  return isTheme(saved) ? saved : DEFAULT_THEME;
}

/** Only from Server Actions. */
export async function rememberTheme(theme: Theme) {
  (await cookies()).set(THEME_COOKIE, theme, {
    path: "/",
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    maxAge: 60 * 60 * 24 * 365,
  });
}
