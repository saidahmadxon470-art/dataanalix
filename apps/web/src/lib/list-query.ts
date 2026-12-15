/** What a list page reads from its address: plain strings, checked before they reach the API. */

type Raw = Record<string, string | string[] | undefined>;

export const PAGE_SIZE = 12;

export function one(raw: Raw, name: string): string {
  const value = raw[name];
  return (Array.isArray(value) ? value[0] : value) ?? "";
}

/** The value if it is one of `allowed`, else the first of them (the default). */
export function choice<T extends string>(raw: Raw, name: string, allowed: readonly T[]): T {
  const value = one(raw, name);
  return (allowed as readonly string[]).includes(value) ? (value as T) : allowed[0];
}

export function offsetOf(raw: Raw): number {
  const value = Number.parseInt(one(raw, "offset"), 10);
  return Number.isFinite(value) && value > 0 ? Math.min(value, 100_000) : 0;
}

export function dateOf(raw: Raw, name: string): string {
  return /^\d{4}-\d{2}-\d{2}$/.test(one(raw, name)) ? one(raw, name) : "";
}

/** A query string from the entries that have a value; "" when none do. */
export function query(entries: Record<string, string | number | undefined>): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(entries)) {
    if (value !== undefined && value !== "" && value !== 0) params.set(key, String(value));
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}
