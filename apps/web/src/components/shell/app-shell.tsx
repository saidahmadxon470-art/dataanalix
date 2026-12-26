import Link from "next/link";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { logOut } from "@/actions/auth";
import { Icon } from "@/components/icons";
import { LanguageSwitch } from "@/components/language-switch";
import { Logo } from "@/components/logo";

import { MenuLink } from "./menu-link";
import { Nav, Tabs, type NavItem } from "./nav";

type Props = {
  /** Telegram accounts have none. */
  email: string | null;
  name: string | null;
  /** Version of the picture (cache key) when the user has one. */
  avatar?: string | null;
  /** Shows the knowledge base menu; the API still checks every request. */
  knowledge?: boolean;
  /** Whether the analyst's part of the menu was left unfolded. */
  toolsOpen?: boolean;
  children: ReactNode;
};

type Translate = ReturnType<typeof useTranslations<never>>;

/** Tools that an owner of a shop can do without. Also listed on the settings page, for phones. */
export const analystTools = (t: Translate, knowledge: boolean): NavItem[] => [
  { href: "/charts", label: t("nav.charts"), icon: "chart" },
  { href: "/projects", label: t("nav.projects"), icon: "projects" },
  { href: "/history", label: t("nav.history"), icon: "history" },
  { href: "/usage", label: t("nav.usage"), icon: "usage" },
  ...(knowledge
    ? ([
        { href: "/knowledge", label: t("nav.knowledge"), icon: "book" },
        { href: "/evaluation", label: t("nav.evaluation"), icon: "shield" },
      ] satisfies NavItem[])
    : []),
];

export function AppShell({
  email,
  name,
  avatar = null,
  knowledge = false,
  toolsOpen = false,
  children,
}: Props) {
  const t = useTranslations();
  const items: NavItem[] = [
    { href: "/dashboard", label: t("nav.home"), icon: "home" },
    { href: "/datasets", label: t("nav.files"), icon: "table" },
    { href: "/analyst", label: t("nav.assistant"), short: t("nav.assistantShort"), icon: "analyst" },
    { href: "/reports", label: t("nav.reports"), icon: "report" },
    { href: "/settings", label: t("nav.settings"), short: t("nav.settingsShort"), icon: "settings" },
  ];
  const label = name || email || t("nav.profile");
  const picture = (
    <Picture avatar={avatar} initial={label.trim().charAt(0).toUpperCase()} />
  );
  const menuItem = "flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-left hover:bg-canvas";

  return (
    <div className="min-h-dvh lg:pl-72">
      <a
        href="#content"
        className="sr-only rounded-full bg-solid px-5 py-3 font-semibold focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-30"
      >
        {t("common.skipToContent")}
      </a>

      <aside className="glass fixed inset-y-4 left-4 hidden w-64 flex-col gap-5 overflow-y-auto rounded-card p-3 lg:flex print:hidden">
        <Link href="/dashboard" className="px-3 pt-3">
          <Logo />
        </Link>
        <Nav
          items={items}
          tools={analystTools(t, knowledge)}
          label={t("nav.main")}
          toolsLabel={t("nav.analysts")}
          toolsOpen={toolsOpen}
        />
        <div className="mt-auto flex flex-col gap-2">
          <LanguageSwitch />
          <button
            popoverTarget="user-menu"
            className="flex min-h-12 w-full items-center gap-3 rounded-full py-1.5 pr-3 pl-1.5 text-left font-medium hover:bg-surface"
          >
            {picture}
            <span className="min-w-0 flex-1 truncate">{label}</span>
            <Icon name="chevron" className="size-4 rotate-180 text-muted" />
            <span className="sr-only">{t("nav.userMenu")}</span>
          </button>
        </div>
      </aside>

      <header className="flex items-center justify-between gap-3 px-4 pt-3 lg:hidden print:hidden">
        <Link href="/dashboard">
          <Logo />
        </Link>
        <button
          popoverTarget="user-menu"
          aria-label={t("nav.userMenu")}
          className="glass rounded-full p-1"
        >
          {picture}
        </button>
      </header>

      <div
        id="user-menu"
        popover="auto"
        className="glass-bar fixed inset-auto top-16 right-4 m-0 w-72 rounded-card !bg-solid p-2 text-ink lg:top-auto lg:right-auto lg:bottom-24 lg:left-6"
      >
        <div className="px-3 pt-2 pb-3">
          <p className="truncate font-semibold">{label}</p>
          {email && email !== label && <p className="truncate text-sm text-muted">{email}</p>}
        </div>
        <div className="pb-2 lg:hidden">
          <LanguageSwitch />
        </div>
        <MenuLink href="/settings" className={menuItem}>
          <Icon name="user" />
          {t("nav.profile")}
        </MenuLink>
        <MenuLink href="/help" className={menuItem}>
          <Icon name="help" />
          {t("nav.help")}
        </MenuLink>
        <MenuLink href="/feedback" className={menuItem}>
          <Icon name="message" />
          {t("nav.feedback")}
        </MenuLink>
        <form action={logOut} className="mt-1 border-t border-line pt-1">
          <button className={menuItem}>
            <Icon name="logout" />
            {t("nav.logout")}
          </button>
        </form>
      </div>

      <main
        id="content"
        className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 pt-5 pb-32 sm:px-6 lg:gap-7 lg:px-8 lg:pt-8 lg:pb-12"
      >
        {children}
      </main>

      <Tabs items={items} label={t("nav.main")} />
    </div>
  );
}

function Picture({ avatar, initial }: { avatar: string | null; initial: string }) {
  return avatar ? (
    // eslint-disable-next-line @next/next/no-img-element -- a private image from our own route
    <img
      src={`/api/avatar?v=${encodeURIComponent(avatar)}`}
      alt=""
      width={36}
      height={36}
      className="size-9 rounded-full object-cover"
    />
  ) : (
    <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-brand-600 font-semibold text-white">
      {initial}
    </span>
  );
}
