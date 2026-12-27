import type { ReactNode } from "react";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`glass rounded-card p-5 sm:p-6 ${className}`}>{children}</div>;
}

/** A titled block of a page. The heading gives screen readers a landmark to jump to. */
export function Section({
  title,
  action,
  children,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="flex min-w-0 flex-col gap-3">
      <div className="flex min-h-8 items-center justify-between gap-3 px-1">
        <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  menu,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  /** What is seldom needed. On a phone it stands beside the title, not on a line of its own. */
  menu?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end gap-x-2 gap-y-4 px-1">
      <div className={`min-w-0 flex-1 sm:min-w-72 ${menu ? "" : "max-sm:basis-full"}`}>
        <h1 className="text-3xl font-bold tracking-tight break-words">{title}</h1>
        {description && <p className="mt-1 max-w-prose text-muted">{description}</p>}
      </div>
      {actions && (
        <div className={`flex flex-wrap gap-2 ${menu ? "max-sm:order-last max-sm:w-full" : ""}`}>
          {actions}
        </div>
      )}
      {menu && <div className="self-start sm:self-end">{menu}</div>}
    </div>
  );
}
