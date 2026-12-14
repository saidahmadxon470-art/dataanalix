import type { ReactNode } from "react";

import { Icon, type IconName } from "./icons";
import { RetryButton } from "./retry-button";

export function EmptyState({
  icon,
  title,
  body,
  action,
}: {
  icon: IconName;
  title: string;
  body: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-card border border-dashed border-line bg-surface px-6 py-8 text-center">
      <span className="rounded-full bg-brand-50 p-3 text-brand-600">
        <Icon name={icon} />
      </span>
      <p className="font-semibold">{title}</p>
      <p className="max-w-sm text-sm text-muted">{body}</p>
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function ErrorState({
  message,
  retry,
  action,
}: {
  message: string;
  /** The label of a button that reloads the page's data. */
  retry?: string;
  action?: ReactNode;
}) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-3 rounded-card border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
    >
      <Icon name="alert" />
      <span className="flex-1">{message}</span>
      {retry ? <RetryButton label={retry} /> : action}
    </div>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-line motion-reduce:animate-none ${className}`} />;
}
