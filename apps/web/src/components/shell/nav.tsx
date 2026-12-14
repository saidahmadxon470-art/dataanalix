"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { Icon, type IconName } from "@/components/icons";

export type NavItem = {
  href: string;
  label: string;
  icon: IconName;
  /** Other paths that belong to this item. */
  also?: string;
  soon?: string;
};

const inside = (pathname: string, root: string) =>
  pathname === root || pathname.startsWith(`${root}/`);

export function Nav({ items, label }: { items: NavItem[]; label: string }) {
  const pathname = usePathname();
  return (
    <nav aria-label={label} className="flex flex-col gap-1">
      {items.map((item) => {
        const active = inside(pathname, item.href) || (!!item.also && inside(pathname, item.also));
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            // Close the mobile drawer; the desktop sidebar is not a popover.
            onClick={(event) => event.currentTarget.closest<HTMLElement>("[popover]")?.hidePopover()}
            className="flex min-h-10 items-center gap-3 rounded-lg px-3 text-sm font-medium text-night-text hover:bg-night-soft hover:text-white focus-visible:outline-brand-300 aria-[current=page]:bg-night-soft aria-[current=page]:text-white"
          >
            <Icon name={item.icon} className={active ? "size-5 text-brand-300" : "size-5"} />
            <span className="flex-1">{item.label}</span>
            {item.soon && (
              <span className="rounded-full border border-night-text/30 px-2 text-[0.7rem]">
                {item.soon}
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}
