"use client";

import { useRouter } from "next/navigation";

import { buttonClass } from "./button";

/** Asks the server to render the current page again. */
export function RetryButton({ label }: { label: string }) {
  const router = useRouter();
  return (
    <button type="button" className={buttonClass("secondary")} onClick={() => router.refresh()}>
      {label}
    </button>
  );
}
