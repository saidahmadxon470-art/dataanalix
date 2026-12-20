/**
 * The Content-Security-Policy of every page. Scripts run only if they carry this request's
 * nonce (Next.js adds it to its own), so a script injected into a page does not run.
 * The browser never talks to Supabase or the API: everything goes through this server.
 */
export function contentSecurityPolicy(nonce: string, development: boolean): string {
  const directives = [
    "default-src 'self'",
    // Development tooling evaluates code; production does not.
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${development ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'", // styles cannot run code; Next and charts set some inline
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    `connect-src 'self'${development ? " ws: wss:" : ""}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ];
  if (!development) directives.push("upgrade-insecure-requests");
  return directives.join("; ");
}

export const newNonce = () => btoa(crypto.randomUUID());
