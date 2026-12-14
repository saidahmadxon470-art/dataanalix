import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";

import { Card } from "./card";

export function AuthCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="w-full max-w-sm">
      <Card className="flex flex-col gap-5 !p-6">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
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

export function Notice({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="rounded-lg border border-brand-100 bg-brand-50 px-3 py-2 text-sm">
      {children}
    </p>
  );
}
