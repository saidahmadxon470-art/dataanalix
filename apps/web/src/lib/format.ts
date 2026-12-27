/** Written where there is no value. */
export const NOTHING = "–";

const UNITS = ["B", "KB", "MB"] as const;

/**
 * "1.9 MB", with the number written the language's way. The unit is ours: for Uzbek the
 * browser's own unit names come out in Cyrillic.
 */
export function fileSize(format: { number(value: number, options?: object): string }, bytes: number) {
  const step = bytes < 1024 ? 0 : bytes < 1024 * 1024 ? 1 : 2;
  return `${format.number(bytes / 1024 ** step, { maximumFractionDigits: 1 })} ${UNITS[step]}`;
}

/** Ids from a URL or a form are checked before they become part of an API path. */
export const isUuid = (value: unknown): value is string =>
  typeof value === "string" &&
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
