"use client";

import Link from "next/link";
import type { ComponentProps } from "react";

/** A link inside a popover. The header stays between pages, so the menu has to be closed. */
export function MenuLink(props: ComponentProps<typeof Link>) {
  return (
    <Link
      {...props}
      onClick={(event) => event.currentTarget.closest<HTMLElement>("[popover]")?.hidePopover()}
    />
  );
}
