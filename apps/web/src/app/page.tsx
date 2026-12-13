import { ApiStatus } from "@/components/api-status";
import { LanguageSwitch } from "@/components/language-switch";
import { TextLink } from "@/components/ui";
import { getUser } from "@/lib/auth/session";
import { getApiHealth } from "@/lib/api-health";
import { getDictionary } from "@/lib/i18n/server";

export default async function Home() {
  const [t, user, health] = await Promise.all([getDictionary(), getUser(), getApiHealth()]);
  return (
    <main className="mx-auto flex max-w-2xl flex-col gap-6 px-6 py-24">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-semibold tracking-tight">DATAANALIX</h1>
        <LanguageSwitch />
      </div>
      <p className="text-zinc-600 dark:text-zinc-400">{t.tagline}</p>
      <nav className="flex gap-6">
        {user ? (
          <TextLink href="/dashboard">{t.nav.dashboard}</TextLink>
        ) : (
          <>
            <TextLink href="/login">{t.login.title}</TextLink>
            <TextLink href="/signup">{t.login.signup}</TextLink>
          </>
        )}
      </nav>
      <ApiStatus health={health} />
    </main>
  );
}
