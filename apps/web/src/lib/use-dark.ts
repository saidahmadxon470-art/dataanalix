"use client";

import { useSyncExternalStore } from "react";

const query = "(prefers-color-scheme: dark)";

const isDark = () => {
  const theme = document.documentElement.dataset.theme;
  return theme === "dark" || (theme !== "light" && !!window.matchMedia?.(query).matches);
};

function watch(changed: () => void) {
  const media = window.matchMedia?.(query);
  const attributes = new MutationObserver(changed);
  attributes.observe(document.documentElement, { attributeFilter: ["data-theme"] });
  media?.addEventListener("change", changed);
  return () => {
    attributes.disconnect();
    media?.removeEventListener("change", changed);
  };
}

/** Whether the page is dark now: for what CSS cannot reach, a canvas. */
export const useDark = () => useSyncExternalStore(watch, isDark, () => false);
