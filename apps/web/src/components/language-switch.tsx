import { setLanguage } from "@/actions/language";
import { LOCALES } from "@/lib/i18n/dictionaries";
import { getDictionary, getLocale } from "@/lib/i18n/server";

export async function LanguageSwitch() {
  const [t, current] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <form action={setLanguage} aria-label={t.nav.language} className="flex gap-1 text-sm">
      {LOCALES.map((locale) => (
        <button
          key={locale}
          name="locale"
          value={locale}
          aria-pressed={locale === current}
          className="rounded-md px-2 py-1 font-medium uppercase text-muted aria-pressed:bg-brand-50 aria-pressed:text-brand-700"
        >
          {locale}
        </button>
      ))}
    </form>
  );
}
