import Link from "next/link";

/** Parts of one page, each with its own address. */
export function PageTabs({
  label,
  tabs,
}: {
  label: string;
  tabs: { href: string; label: string; current: boolean }[];
}) {
  return (
    <nav
      aria-label={label}
      className="glass flex max-w-full gap-1 self-start overflow-x-auto rounded-full p-1"
    >
      {tabs.map((tab) => (
        <Link
          key={tab.href}
          href={tab.href}
          aria-current={tab.current ? "page" : undefined}
          className="flex min-h-10 items-center rounded-full px-3.5 text-sm font-medium whitespace-nowrap text-muted hover:text-ink aria-[current=page]:bg-brand-600 aria-[current=page]:text-white sm:px-5"
        >
          {tab.label}
        </Link>
      ))}
    </nav>
  );
}
