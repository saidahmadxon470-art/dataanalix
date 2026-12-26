"use client";

import { useId, useRef, type ReactNode, type Ref } from "react";

import { buttonClass } from "./button";
import { Icon, type IconName } from "./icons";

/** The native <dialog>: the browser traps focus, closes on Escape and returns focus. */
export function Modal({
  ref,
  title,
  closeLabel,
  children,
}: {
  ref: Ref<HTMLDialogElement>;
  title: string;
  closeLabel: string;
  children: ReactNode;
}) {
  const titleId = useId();
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      className="glass-bar m-auto w-[min(30rem,calc(100%-1.5rem))] rounded-card !bg-solid p-6 text-left text-ink backdrop:bg-night/45"
    >
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 id={titleId} className="text-xl font-semibold tracking-tight">
          {title}
        </h2>
        <form method="dialog">
          <button
            aria-label={closeLabel}
            className="flex size-9 items-center justify-center rounded-full bg-canvas text-muted hover:text-ink"
          >
            <Icon name="close" />
          </button>
        </form>
      </div>
      {children}
    </dialog>
  );
}

/** A window behind a button of its own. */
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
  return (
    <>
      <button type="button" className={buttonClass(variant)} onClick={() => ref.current?.showModal()}>
        {icon && <Icon name={icon} className="size-4" />}
        {label}
      </button>
      <Modal ref={ref} title={title} closeLabel={closeLabel}>
        {children}
      </Modal>
    </>
  );
}
