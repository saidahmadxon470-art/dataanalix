import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { LanguageSwitch } from "@/components/language-switch";
import { Logo } from "@/components/logo";

export default async function AuthLayout({ children }: LayoutProps<"/">) {
  const t = await getTranslations();
  return (
    <div className="flex min-h-dvh flex-col lg:grid lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <aside className="hidden flex-col gap-16 bg-night p-10 text-white lg:flex">
        <Logo />
        <p className="my-auto max-w-sm pb-24 text-3xl leading-tight font-semibold">{t("brand.tagline")}</p>
      </aside>
      <div className="flex flex-1 flex-col">
        <header className="flex items-center justify-between px-6 py-4">
          <Link href="/" className="lg:invisible">
            <Logo />
          </Link>
          <LanguageSwitch />
        </header>
        <main className="flex flex-1 items-start justify-center px-4 py-8 sm:items-center">
          {children}
        </main>
      </div>
    </div>
  );
}
