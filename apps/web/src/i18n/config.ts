// Safe to import anywhere, including client code. To add a language: add it here, add
// messages/<code>.json, and allow the code in the database and the API (docs/i18n.md).

/** In the order they are offered. */
export const LOCALES = ["uz", "ru", "en"] as const;
export type Locale = (typeof LOCALES)[number];

export const DEFAULT_LOCALE: Locale = "en";
export const LOCALE_COOKIE = "dataanalix-locale";

/** Each language is named in itself, so its speakers can find it. */
export const LOCALE_NAMES: Record<Locale, string> = {
  en: "English",
  uz: "O'zbekcha",
  ru: "Русский",
};
/** For the switch: what fits on one key, in the letters of the language. */
export const LOCALE_SHORT: Record<Locale, string> = { en: "En", uz: "O'z", ru: "Ру" };

export const isLocale = (value: unknown): value is Locale => LOCALES.includes(value as Locale);

/** The best supported language from an Accept-Language header, else the default. */
export function negotiateLocale(header: string | null | undefined): Locale {
  const wanted = (header ?? "")
    .split(",")
    .map((part) => {
      const [tag, ...params] = part.trim().split(";");
      const q = params.find((p) => p.trim().startsWith("q="));
      return { language: tag.split("-")[0].toLowerCase(), q: q ? Number(q.trim().slice(2)) : 1 };
    })
    .filter((entry) => entry.q > 0)
    .sort((a, b) => b.q - a.q); // stable: equal weights keep the header's order
  return wanted.map((entry) => entry.language).find(isLocale) ?? DEFAULT_LOCALE;
}
