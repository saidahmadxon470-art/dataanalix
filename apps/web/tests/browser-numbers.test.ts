import { afterEach, describe, expect, it } from "vitest";

import { repairUzbekNumbers } from "@/i18n/browser-numbers";

const real = Intl.NumberFormat;
afterEach(() => {
  Intl.NumberFormat = real;
});

const uzbek = () => new Intl.NumberFormat("uz").format(2005.5).replace(/\s/g, " ");

describe("Uzbek numbers in the browser", () => {
  it("are repaired where the browser has no Uzbek data", () => {
    // A browser that answers for Uzbek with English rules.
    Intl.NumberFormat = function (
      locales?: string | Intl.Locale,
      options?: Intl.NumberFormatOptions,
    ) {
      return new real(String(locales) === "uz" ? "en" : locales, options);
    } as unknown as typeof Intl.NumberFormat;
    Intl.NumberFormat.supportedLocalesOf = real.supportedLocalesOf;
    expect(uzbek()).toBe("2,005.5");

    repairUzbekNumbers();
    expect(uzbek()).toBe("2 005,5");
    expect(new Intl.NumberFormat("en").format(2005.5)).toBe("2,005.5");
    const asObject = new Intl.NumberFormat(new Intl.Locale("uz")).format(2005.5);
    expect(asObject.replace(/\s/g, " ")).toBe("2 005,5");
  });

  it("are left alone where the browser gets them right", () => {
    repairUzbekNumbers();
    expect(Intl.NumberFormat).toBe(real);
  });
});
