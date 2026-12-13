import Link from "next/link";

import { logOut } from "@/actions/auth";
import { LanguageSwitch } from "@/components/language-switch";
import { requireUser } from "@/lib/auth/session";
import { getDictionary } from "@/lib/i18n/server";

export default async function AppLayout({ children }: LayoutProps<"/">) {
  const user = await requireUser();
  const t = await getDictionary();
  return (
    <div className="min-h-screen">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-200 px-6 py-3 dark:border-zinc-800">
        <nav className="flex items-center gap-5 text-sm">
          <Link href="/dashboard" className="font-semibold tracking-tight">
            DATAANALIX
          </Link>
          <Link href="/dashboard">{t.nav.dashboard}</Link>
          <Link href="/profile">{t.nav.profile}</Link>
        </nav>
        <div className="flex items-center gap-4 text-sm">
          <span className="hidden text-zinc-500 sm:inline">{user.email}</span>
          <LanguageSwitch />
          <form action={logOut}>
            <button className="rounded-md border border-zinc-300 px-3 py-1.5 dark:border-zinc-700">
              {t.nav.logout}
            </button>
          </form>
        </div>
      </header>
      <main className="mx-auto flex max-w-2xl flex-col gap-6 px-6 py-10">{children}</main>
    </div>
  );
}
