"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { Icon, type IconName } from "@/components/icons";
import { TOOLS_COOKIE } from "@/lib/shell";

export type NavItem = {
  href: string;
  label: string;
  /** For the bar at the bottom of a phone, where there is room for one word. */
  short?: string;
  icon: IconName;
};

const inside = (pathname: string, root: string) =>
  pathname === root || pathname.startsWith(`${root}/`);

const link =
  "flex min-h-11 items-center gap-3 rounded-full px-4 font-medium text-ink hover:bg-surface " +
  "aria-[current=page]:bg-brand-600 aria-[current=page]:text-white aria-[current=page]:hover:bg-brand-600";

function Links({ items }: { items: NavItem[] }) {
  const pathname = usePathname();
  return items.map((item) => (
    <Link
      key={item.href}
      href={item.href}
      aria-current={inside(pathname, item.href) ? "page" : undefined}
      className={link}
    >
      <Icon name={item.icon} />
      <span className="min-w-0 truncate">{item.label}</span>
    </Link>
  ));
}

/**
 * The menu beside the page. Five entries are what an owner needs; the tools of an analyst are
 * folded under one line and stay as they were left.
 */
export function Nav({
  items,
  tools,
  label,
  toolsLabel,
  toolsOpen,
}: {
  items: NavItem[];
  tools: NavItem[];
  label: string;
  toolsLabel: string;
  toolsOpen: boolean;
}) {
  const pathname = usePathname();
  const here = tools.some((item) => inside(pathname, item.href));
  return (
    <nav aria-label={label} className="flex flex-col gap-1">
      <Links items={items} />
      <details
        className="fold mt-2 border-t border-line pt-3"
        open={toolsOpen || here}
        onToggle={(event) => {
          const open = event.currentTarget.open ? "1" : "0";
          document.cookie = `${TOOLS_COOKIE}=${open}; path=/; max-age=31536000; samesite=lax`;
        }}
      >
        <summary className="flex min-h-10 items-center justify-between rounded-full px-4 text-sm font-medium text-muted hover:text-ink">
          {toolsLabel}
          <Icon name="chevron" className="fold-arrow size-4" />
        </summary>
        <div className="mt-1 flex flex-col gap-1">
          <Links items={tools} />
        </div>
      </details>
    </nav>
  );
}

/** The bar at the bottom of a phone, within reach of a thumb. */
export function Tabs({ items, label }: { items: NavItem[]; label: string }) {
  const pathname = usePathname();
  const active = items.find((item) => inside(pathname, item.href)) ?? items[items.length - 1];
  return (
    <nav
      aria-label={label}
      className="glass-bar fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-20 flex rounded-full p-1.5 lg:hidden print:hidden"
    >
      {items.map((item) => (
        <Link
          key={item.href}
          href={item.href}
          aria-current={item === active ? "page" : undefined}
          className="flex min-h-12 min-w-0 flex-1 flex-col items-center justify-center gap-0.5 rounded-full px-1 text-muted aria-[current=page]:bg-brand-50 aria-[current=page]:text-brand-700"
        >
          <Icon name={item.icon} className="size-6" />
          <span className="max-w-full truncate text-[0.7rem] leading-none font-medium">
            {item.short ?? item.label}
          </span>
        </Link>
      ))}
    </nav>
  );
}
