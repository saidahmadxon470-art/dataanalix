import Link from "next/link";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { logOut } from "@/actions/auth";
import { buttonClass } from "@/components/button";
import { Icon } from "@/components/icons";
import { LanguageSwitch } from "@/components/language-switch";
import { Logo, LogoMark } from "@/components/logo";
import { MenuLink } from "./menu-link";
import { Nav, type NavItem } from "./nav";

type Props = {
  /** Telegram accounts have none. */
  email: string | null;
  name: string | null;
  /** Version of the picture (cache key) when the user has one. */
  avatar?: string | null;
  /** Shows the knowledge base menu; the API still checks every request. */
  knowledge?: boolean;
  children: ReactNode;
};

export function AppShell({ email, name, avatar = null, knowledge = false, children }: Props) {
  const t = useTranslations();
  const items: NavItem[] = [
    { href: "/dashboard", label: t("nav.dashboard"), icon: "dashboard" },
    { href: "/projects", label: t("nav.projects"), icon: "projects", also: "/workspaces" },
    { href: "/datasets", label: t("nav.datasets"), icon: "datasets" },
    { href: "/charts", label: t("nav.charts"), icon: "chart" },
    { href: "/analyst", label: t("nav.analyst"), icon: "analyst" },
    { href: "/reports", label: t("nav.reports"), icon: "report" },
    { href: "/history", label: t("nav.history"), icon: "history" },
    { href: "/usage", label: t("nav.usage"), icon: "usage" },
    ...(knowledge
      ? [
          { href: "/knowledge", label: t("nav.knowledge"), icon: "book" } satisfies NavItem,
          { href: "/evaluation", label: t("nav.evaluation"), icon: "chart" } satisfies NavItem,
        ]
      : []),
    { href: "/help", label: t("nav.help"), icon: "book" },
    { href: "/feedback", label: t("nav.feedback"), icon: "analyst" },
    { href: "/settings", label: t("nav.settings"), icon: "settings" },
  ];
  const sidebar = (
    <div className="flex h-full flex-col gap-6 overflow-y-auto bg-night p-4">
      <Link href="/dashboard" className="px-2 pt-1 text-white focus-visible:outline-brand-300">
        <Logo tagline={t("brand.tagline")} />
      </Link>
      <Nav items={items} label={t("nav.main")} />
    </div>
  );
  const label = name || email || t("nav.profile");
  const initial = label.trim().charAt(0).toUpperCase();

  return (
    <div className="min-h-dvh lg:pl-64">
      <a
        href="#content"
        className="sr-only rounded-lg bg-surface px-4 py-2 font-semibold focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-20"
      >
        {t("common.skipToContent")}
      </a>

      <aside className="fixed inset-y-0 left-0 hidden w-64 lg:block">{sidebar}</aside>

      {/* Phone and tablet: the same sidebar as a drawer. Escape or a tap outside closes it. */}
      <div
        id="drawer"
        popover="auto"
        className="fixed inset-y-0 left-0 m-0 h-dvh max-h-none w-72 max-w-[85vw] border-0 p-0 backdrop:bg-night/50"
      >
        <button
          popoverTarget="drawer"
          popoverTargetAction="hide"
          aria-label={t("common.close")}
          className="absolute top-4 right-3 rounded-md p-1.5 text-night-text"
        >
          <Icon name="close" />
        </button>
        {sidebar}
      </div>

      <header className="sticky top-0 z-10 flex h-16 items-center justify-between gap-3 border-b border-line bg-surface px-4 sm:px-6">
        <div className="flex items-center gap-3 lg:invisible">
          <button
            popoverTarget="drawer"
            aria-label={t("nav.openMenu")}
            className={buttonClass("secondary", "!px-2.5")}
          >
            <Icon name="menu" />
          </button>
          <Link href="/dashboard" aria-label="DATAANALIX">
            <LogoMark />
          </Link>
        </div>

        <div className="ml-auto">
          <LanguageSwitch />
        </div>
        <button
          popoverTarget="user-menu"
          className="flex items-center gap-2 rounded-lg p-1.5 text-sm font-medium hover:bg-canvas"
        >
          {avatar ? (
            // eslint-disable-next-line @next/next/no-img-element -- a private image from our own route
            <img
              src={`/api/avatar?v=${encodeURIComponent(avatar)}`}
              alt=""
              width={32}
              height={32}
              className="size-8 rounded-full object-cover"
            />
          ) : (
            <span className="flex size-8 items-center justify-center rounded-full bg-brand-600 font-semibold text-white">
              {initial}
            </span>
          )}
          <span className="hidden max-w-48 truncate sm:inline">{label}</span>
          <Icon name="chevron" className="size-4 text-muted" />
          <span className="sr-only">{t("nav.userMenu")}</span>
        </button>
      </header>

      <div
        id="user-menu"
        popover="auto"
        className="fixed inset-auto top-14 right-4 m-0 w-64 rounded-card border border-line bg-surface p-2 text-sm text-ink shadow-lg"
      >
        <div className="border-b border-line px-2 py-2">
          <p className="truncate font-semibold">{label}</p>
          {email && email !== label && <p className="truncate text-muted">{email}</p>}
        </div>
        <MenuLink
          href="/settings"
          className="mt-1 flex items-center gap-2 rounded-md px-2 py-2 hover:bg-canvas"
        >
          <Icon name="user" className="size-4" />
          {t("nav.profile")}
        </MenuLink>
        <form action={logOut} className="border-t border-line pt-1">
          <button className="flex w-full items-center gap-2 rounded-md px-2 py-2 text-left hover:bg-canvas">
            <Icon name="logout" className="size-4" />
            {t("nav.logout")}
          </button>
        </form>
      </div>

      <main id="content" className="mx-auto flex w-full max-w-6xl flex-col gap-8 p-4 sm:p-6 lg:p-8">
        {children}
      </main>
    </div>
  );
}
