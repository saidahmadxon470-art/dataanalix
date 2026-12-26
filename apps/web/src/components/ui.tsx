import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";

import { Card } from "./card";
import { Icon } from "./icons";

export function AuthCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="w-full max-w-sm">
      <Card className="flex flex-col gap-5 !p-6">
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {children}
      </Card>
    </section>
  );
}

export function TextLink(props: ComponentProps<typeof Link>) {
  return (
    <Link className="font-medium text-brand-700 underline-offset-4 hover:underline" {...props} />
  );
}

/** The way back to the list a page belongs to. */
export function BackLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="-mb-4 inline-flex min-h-9 items-center gap-1 self-start pr-3 font-medium text-brand-700"
    >
      <Icon name="chevron" className="size-5 rotate-90" />
      {children}
    </Link>
  );
}

export function Notice({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="rounded-lg border border-brand-100 bg-brand-50 px-3 py-2 text-sm">
      {children}
    </p>
  );
}

/** Something that most readers do not need, one tap away. */
export function Fold({
  label,
  children,
  open = false,
  className = "",
}: {
  label: ReactNode;
  children: ReactNode;
  open?: boolean;
  className?: string;
}) {
  return (
    <details className={`fold group min-w-0 ${className}`} open={open}>
      <summary className="inline-flex min-h-9 items-center gap-1 rounded-md text-sm font-medium text-brand-700">
        {label}
        <Icon name="chevron" className="fold-arrow size-4" />
      </summary>
      <div className="mt-2">{children}</div>
    </details>
  );
}
