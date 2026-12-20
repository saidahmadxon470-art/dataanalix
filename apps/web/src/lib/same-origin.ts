/**
 * Whether a state-changing request came from this site's own pages.
 *
 * The session cookie is `SameSite=Lax`, which already keeps other sites from sending it with a
 * POST. This check also refuses sibling sites (another port or subdomain), which Lax allows.
 * Browsers say where a request came from in `Sec-Fetch-Site`; older ones only send `Origin`.
 * A request with neither is not a browser acting for a visitor, and carries no cookie of theirs.
 */
export function isSameOrigin(request: Request): boolean {
  const site = request.headers.get("sec-fetch-site");
  if (site) return site === "same-origin";
  const origin = request.headers.get("origin");
  if (!origin) return true;
  try {
    return new URL(origin).host === (request.headers.get("host") ?? new URL(request.url).host);
  } catch {
    return false;
  }
}
