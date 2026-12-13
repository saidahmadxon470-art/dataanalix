import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";

export function AuthCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex w-full max-w-sm flex-col gap-5">
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      {children}
    </section>
  );
}

export function TextLink(props: ComponentProps<typeof Link>) {
  return (
    <Link
      className="font-medium text-emerald-700 underline-offset-4 hover:underline dark:text-emerald-400"
      {...props}
    />
  );
}

export function Notice({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="rounded-md bg-zinc-100 px-3 py-2 text-sm dark:bg-zinc-900">
      {children}
    </p>
  );
}
