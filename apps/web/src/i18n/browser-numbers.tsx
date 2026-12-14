"use client";

import type { ReactNode } from "react";

/**
 * Some browsers list Uzbek as supported but have no data for it, and write 2005 the English
 * way while the server writes "2 005". Ukrainian number rules match the server's Uzbek ones
 * exactly (spaces, decimal comma, "87,5%"), so numbers, and only numbers, borrow them.
 */
export function repairUzbekNumbers() {
  if (!new Intl.NumberFormat("uz").format(0.5).includes(".")) return;
  const Native = Intl.NumberFormat;
  // A locale arrives as a string or, from the message formatter, as an Intl.Locale.
  const near = (locale: Intl.UnicodeBCP47LocaleIdentifier | Intl.Locale) =>
    /^uz(-|$)/.test(String(locale)) ? "uk" : locale;
  const Repaired = function (
    locales?: Intl.LocalesArgument,
    options?: Intl.NumberFormatOptions,
  ) {
    type One = Intl.UnicodeBCP47LocaleIdentifier | Intl.Locale;
    const wanted = Array.isArray(locales)
      ? (locales as One[]).map(near)
      : locales && near(locales as One);
    return new Native(wanted as Intl.LocalesArgument, options);
  };
  Repaired.prototype = Native.prototype;
  Repaired.supportedLocalesOf = Native.supportedLocalesOf.bind(Native);
  Intl.NumberFormat = Repaired as unknown as typeof Intl.NumberFormat;
}

// When this file loads. It has to wrap the message provider: the provider remembers the
// formatter it finds when it first renders.
if (typeof window !== "undefined") repairUzbekNumbers();

export function BrowserNumbers({ children }: { children: ReactNode }) {
  return children;
}
