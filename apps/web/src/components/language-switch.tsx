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
          className="rounded px-2 py-1 uppercase text-zinc-500 aria-pressed:bg-zinc-100 aria-pressed:text-zinc-900 dark:aria-pressed:bg-zinc-800 dark:aria-pressed:text-zinc-100"
        >
          {locale}
        </button>
      ))}
    </form>
  );
}
