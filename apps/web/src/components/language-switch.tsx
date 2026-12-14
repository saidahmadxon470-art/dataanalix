import { useLocale, useTranslations } from "next-intl";

import { setLanguage } from "@/actions/language";
import { LOCALE_NAMES, LOCALES } from "@/i18n/config";

export function LanguageSwitch() {
  const t = useTranslations("nav");
  const current = useLocale();
  return (
    <form action={setLanguage} aria-label={t("language")} className="flex gap-1 text-sm">
      {LOCALES.map((locale) => (
        <button
          key={locale}
          name="locale"
          value={locale}
          lang={locale}
          aria-label={LOCALE_NAMES[locale]}
          title={LOCALE_NAMES[locale]}
          aria-pressed={locale === current}
          className="min-h-9 rounded-md px-2 py-1 font-medium uppercase text-muted hover:bg-canvas aria-pressed:bg-brand-50 aria-pressed:text-brand-700"
        >
          {locale}
        </button>
      ))}
    </form>
  );
}
