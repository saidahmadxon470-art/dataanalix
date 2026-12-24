/**
 * The address visitors use, for links that other sites send them back to. Next.js fills these
 * headers in itself, and behind Caddy they are Caddy's (it drops a visitor's own values).
 * Supabase also checks the result against its list of allowed addresses.
 */
export function siteOrigin(headers: Headers): string {
  const first = (name: string) => headers.get(name)?.split(",")[0].trim();
  return `${first("x-forwarded-proto") ?? "http"}://${first("x-forwarded-host") ?? headers.get("host")}`;
}
