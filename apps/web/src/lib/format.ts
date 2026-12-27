import type { Locale } from "@/i18n/config";

/** Written where there is no value. */
export const NOTHING = "–";

const UNITS: Record<Locale, readonly string[]> = { en: ["B", "KB", "MB"], uz: ["B", "KB", "MB"], ru: ["Б", "КБ", "МБ"] };

/**
 * "1.9 MB", with the number written the language's way. The unit is ours: for Uzbek the
 * browser's own unit names come out in Cyrillic.
 */
export function fileSize(
  format: { number(value: number, options?: object): string },
  bytes: number,
  locale: Locale,
) {
  const step = bytes < 1024 ? 0 : bytes < 1024 * 1024 ? 1 : 2;
  const size = format.number(bytes / 1024 ** step, { maximumFractionDigits: 1 });
  return `${size} ${UNITS[locale][step]}`;
}

/** Ids from a URL or a form are checked before they become part of an API path. */
export const isUuid = (value: unknown): value is string =>
  typeof value === "string" &&
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
