import type { Metadata } from "next";
import Link from "next/link";
import { getLocale, getTranslations } from "next-intl/server";

import { buttonClass } from "@/components/button";
import { Desk } from "@/components/desk/desk";
import { LanguageSwitch } from "@/components/language-switch";
import { Logo } from "@/components/logo";
import { getUser } from "@/lib/auth/session";
import { SITE_URL } from "@/lib/site";
import type { Dashboard } from "@dataanalix/shared-types";

const ABOUT = ["for", "problem"] as const;
const REASONS = ["checked", "ask", "file"] as const;

// What search engines show. In three languages at once, because a robot asks for none and would
// otherwise see only the English page.
export const metadata: Metadata = {
  title: { absolute: "DATAANALIX: data analitika, savdo tahlili, анализ продаж" },
  description:
    "Excel yoki CSV faylni yuklang: savdo, foyda va tovarlar tahlili. Анализ продаж из Excel и CSV. Sales data analytics from your file.",
  alternates: { canonical: `${SITE_URL}/` },
};

/** What the product is, shown by the product: the desk of an invented shop, to be tried at once. */
export default async function LandingPage() {
  const [t, locale, user] = await Promise.all([getTranslations(), getLocale(), getUser()]);
  // Written by scripts/make-sample.py with the code that answers a signed-in owner.
  const sample: Record<string, Dashboard> = (
    await import(`@/components/desk/sample/${locale}.json`)
  ).default;
  const enter = user ? "/dashboard" : "/login";

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-6xl flex-col px-4 sm:px-6">
      <header className="flex items-center justify-between gap-3 py-4">
        <Logo />
        <LanguageSwitch />
      </header>
      <main className="flex flex-col gap-14 pt-8 pb-20 sm:gap-20 sm:pt-16">
        <section className="flex flex-col items-start gap-5 px-1">
          <h1 className="max-w-3xl text-4xl leading-[1.08] font-bold tracking-tight text-balance sm:text-6xl">
            {t("landing.title")}
          </h1>
          <p className="max-w-2xl text-lg text-muted sm:text-xl">{t("landing.lead")}</p>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <Link href={enter} className={buttonClass("primary", "!min-h-13 !px-8 !text-base")}>
              {t(user ? "landing.open" : "landing.start")}
            </Link>
            <a href="#sample" className={buttonClass("secondary", "!min-h-13 !px-6 !text-base")}>
              {t("landing.look")}
            </a>
          </div>
        </section>

        <section className="grid gap-x-10 gap-y-8 px-1 md:grid-cols-2">
          {ABOUT.map((part) => (
            <div key={part}>
              <h2 className="text-2xl font-bold tracking-tight">{t(`landing.${part}Title`)}</h2>
              <p className="mt-1.5 max-w-prose text-muted">{t(`landing.${part}Body`)}</p>
            </div>
          ))}
        </section>

        <section id="sample" className="flex scroll-mt-4 flex-col gap-4">
          <div className="px-1">
            <h2 className="text-2xl font-bold tracking-tight">{t("landing.sampleTitle")}</h2>
            <p className="mt-1 max-w-prose text-muted">{t("landing.sampleNote")}</p>
          </div>
          <Desk
            dataset={{ id: "sample", name: t("landing.sampleTitle") }}
            first={sample["30"]}
            canned={sample}
            query={{ days: 30 }}
            mode="home"
          />
        </section>

        <section className="grid gap-x-10 gap-y-8 px-1 md:grid-cols-3">
          {REASONS.map((reason) => (
            <div key={reason}>
              <h2 className="text-xl font-semibold tracking-tight">{t(`landing.${reason}Title`)}</h2>
              <p className="mt-1.5 text-muted">{t(`landing.${reason}Body`)}</p>
            </div>
          ))}
        </section>

        <section className="glass flex flex-col items-start gap-4 rounded-card p-6 sm:p-8">
          <h2 className="text-2xl font-bold tracking-tight">{t("landing.analystTitle")}</h2>
          <p className="max-w-prose text-muted">{t("landing.analystBody")}</p>
          <p className="max-w-prose text-muted">{t("landing.privacy")}</p>
          <Link href={enter} className={buttonClass("primary")}>
            {t(user ? "landing.open" : "landing.start")}
          </Link>
        </section>
      </main>
    </div>
  );
}
