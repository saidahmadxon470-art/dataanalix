import Link from "next/link";
import type { ReactNode } from "react";

import { Icon, type IconName } from "./icons";

/** A list as phones show it: one pane, a line for each thing, the whole line opens it. */
export function Rows({ children, label }: { children: ReactNode; label?: string }) {
  return (
    <ul aria-label={label} className="glass min-w-0 divide-y divide-line overflow-hidden rounded-card">
      {children}
    </ul>
  );
}

export function Row({
  href,
  icon,
  title,
  note,
  aside,
  download,
}: {
  href: string;
  icon: IconName;
  title: ReactNode;
  note?: ReactNode;
  /** Badges and numbers at the end of the line. */
  aside?: ReactNode;
  download?: boolean;
}) {
  const inside = (
    <>
      <span className="flex size-10 shrink-0 items-center justify-center rounded-md bg-brand-50 text-brand-700">
        <Icon name={icon} />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block font-medium break-words">{title}</span>
        {note && <span className="block text-sm break-words text-muted">{note}</span>}
      </span>
      {aside && <span className="flex shrink-0 items-center gap-2">{aside}</span>}
      <Icon name="chevron" className="size-5 shrink-0 -rotate-90 text-muted" />
    </>
  );
  const look = "flex min-h-16 items-center gap-3 px-4 py-3 hover:bg-solid/60 sm:gap-4 sm:px-5";
  return (
    <li>
      {download ? (
        <a href={href} download className={look}>
          {inside}
        </a>
      ) : (
        <Link href={href} className={look}>
          {inside}
        </Link>
      )}
    </li>
  );
}
