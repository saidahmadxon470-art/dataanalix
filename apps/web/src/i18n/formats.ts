import type { Formats } from "next-intl";

/** Dates are shown in the product's home time zone, not the server's. */
export const TIME_ZONE = "Asia/Tashkent";

/** Named formats: `format.number(value, "percent")`. The language decides the separators. */
export const formats = {
  dateTime: { date: { dateStyle: "medium" }, time: { dateStyle: "medium", timeStyle: "short" } },
  number: {
    decimal: { maximumFractionDigits: 2 },
    percent: { style: "percent", maximumFractionDigits: 1 },
    uzs: { style: "currency", currency: "UZS", maximumFractionDigits: 0 },
    usd: { style: "currency", currency: "USD" },
  },
} satisfies Formats;
