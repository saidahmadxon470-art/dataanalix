import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";

import { ApiStatus } from "@/components/api-status";
import { buttonClass } from "@/components/button";
import { LanguageSwitch } from "@/components/language-switch";
import { Logo } from "@/components/logo";
import { getUser } from "@/lib/auth/session";
import { getApiHealth } from "@/lib/api-health";

async function CurrentApiStatus() {
  return <ApiStatus health={await getApiHealth()} />;
}

export default async function Home() {
  const [t, user] = await Promise.all([getTranslations(), getUser()]);
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="flex items-center justify-between gap-3 border-b border-line bg-surface px-4 py-3 sm:px-8">
        <Logo />
        <LanguageSwitch />
      </header>
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col items-start justify-center gap-6 px-6 py-16">
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">{t("brand.tagline")}</h1>
        <nav className="flex flex-wrap gap-3">
          {user ? (
            <Link href="/dashboard" className={buttonClass()}>
              {t("nav.dashboard")}
            </Link>
          ) : (
            <Link href="/login" className={buttonClass()}>
              {t("login.title")}
            </Link>
          )}
        </nav>
        <Suspense fallback={<ApiStatus health={null} />}>
          <CurrentApiStatus />
        </Suspense>
      </main>
    </div>
  );
}
