import { useLocale, useTranslations } from "next-intl";

import { setLanguage } from "@/actions/language";
import { LOCALE_NAMES, LOCALE_SHORT, LOCALES } from "@/i18n/config";

/** Every language is one tap away, on every page: the first thing a new reader looks for. */
export function LanguageSwitch() {
  const t = useTranslations("nav");
  const current = useLocale();
  return (
    <form
      action={setLanguage}
      aria-label={t("language")}
      className="flex rounded-full border border-line bg-surface p-1 text-sm"
    >
      {LOCALES.map((locale) => (
        <button
          key={locale}
          name="locale"
          value={locale}
          lang={locale}
          aria-label={LOCALE_NAMES[locale]}
          title={LOCALE_NAMES[locale]}
          aria-pressed={locale === current}
          className="min-h-9 min-w-10 flex-1 rounded-full px-2 font-medium text-muted hover:text-ink aria-pressed:bg-solid aria-pressed:text-brand-700 aria-pressed:shadow-sm"
        >
          {LOCALE_SHORT[locale]}
        </button>
      ))}
    </form>
  );
}
