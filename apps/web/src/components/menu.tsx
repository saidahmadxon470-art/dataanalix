"use client";

import Link from "next/link";
import { useId, useRef, type ReactNode } from "react";

import { buttonClass } from "./button";
import { Modal } from "./dialog";
import { Icon, type IconName } from "./icons";

export type MenuItem = {
  label: string;
  icon: IconName;
  /** A page to open, or a file to save when `download` is set. */
  href?: string;
  download?: boolean;
  danger?: boolean;
  /** A window that opens in place of a page. */
  dialog?: { title: string; body: ReactNode };
};

const line = "flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-left hover:bg-canvas";

/** What is done rarely, behind one button, so that the page shows what is done every day. */
export function Menu({
  label,
  closeLabel,
  items,
}: {
  label: string;
  closeLabel: string;
  items: MenuItem[];
}) {
  const id = useId();
  const list = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const dialogs = useRef<(HTMLDialogElement | null)[]>([]);

  /** Opens under its button. Without a script it would open at the top of the window. */
  function place() {
    const at = button.current?.getBoundingClientRect();
    if (!at || !list.current) return;
    list.current.style.top = `${Math.min(at.bottom + 8, window.innerHeight - 80)}px`;
    list.current.style.right = `${Math.max(window.innerWidth - at.right, 12)}px`;
  }

  return (
    <>
      <button
        ref={button}
        type="button"
        popoverTarget={id}
        onClick={place}
        aria-label={label}
        title={label}
        className={buttonClass("secondary", "!w-11 !px-0")}
      >
        <Icon name="more" />
      </button>
      <div
        ref={list}
        id={id}
        popover="auto"
        className="glass-bar fixed inset-auto top-20 right-4 m-0 w-64 rounded-card !bg-solid p-2 text-ink"
      >
        {items.map((item, n) => {
          const inside = (
            <>
              <Icon name={item.icon} />
              <span className="min-w-0">{item.label}</span>
            </>
          );
          const look = `${line} ${item.danger ? "text-red-700" : ""}`;
          const close = () => list.current?.hidePopover?.();
          if (item.dialog) {
            return (
              <button
                key={item.label}
                type="button"
                className={look}
                onClick={() => {
                  close();
                  dialogs.current[n]?.showModal();
                }}
              >
                {inside}
              </button>
            );
          }
          return item.download ? (
            <a key={item.label} href={item.href} download className={look} onClick={close}>
              {inside}
            </a>
          ) : (
            <Link key={item.label} href={item.href ?? "/"} className={look} onClick={close}>
              {inside}
            </Link>
          );
        })}
      </div>
      {items.map(
        (item, n) =>
          item.dialog && (
            <Modal
              key={item.label}
              title={item.dialog.title}
              closeLabel={closeLabel}
              ref={(element) => {
                dialogs.current[n] = element;
              }}
            >
              {item.dialog.body}
            </Modal>
          ),
      )}
    </>
  );
}
