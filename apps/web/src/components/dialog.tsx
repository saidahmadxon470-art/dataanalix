"use client";

import { useId, useRef, type ReactNode } from "react";

import { buttonClass } from "./button";
import { Icon, type IconName } from "./icons";

/** The native <dialog>: the browser traps focus, closes on Escape and returns focus. */
export function Dialog({
  label,
  icon,
  title,
  closeLabel,
  variant = "primary",
  children,
}: {
  label: string;
  icon?: IconName;
  title: string;
  closeLabel: string;
  variant?: "primary" | "secondary";
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  return (
    <>
      <button type="button" className={buttonClass(variant)} onClick={() => ref.current?.showModal()}>
        {icon && <Icon name={icon} className="size-4" />}
        {label}
      </button>
      <dialog
        ref={ref}
        aria-labelledby={titleId}
        className="m-auto w-[min(28rem,calc(100%-2rem))] rounded-card border border-line bg-surface p-6 text-left text-ink backdrop:bg-night/60"
      >
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 id={titleId} className="text-lg font-semibold">
            {title}
          </h2>
          <form method="dialog">
            <button aria-label={closeLabel} className="rounded-md p-1.5 text-muted hover:bg-canvas">
              <Icon name="close" />
            </button>
          </form>
        </div>
        {children}
      </dialog>
    </>
  );
}
