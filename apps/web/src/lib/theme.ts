// Safe to import anywhere. The themes are also allowed by a check in the database.

export const THEMES = ["system", "light", "dark"] as const;
export type Theme = (typeof THEMES)[number];

export const DEFAULT_THEME: Theme = "system";
/** For visitors who are not signed in (login page); a signed-in user's choice is in the profile. */
export const THEME_COOKIE = "dataanalix-theme";

export const isTheme = (value: unknown): value is Theme => THEMES.includes(value as Theme);
