import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

import { redirectFor } from "@/lib/auth/routes";
import { contentSecurityPolicy, newNonce } from "@/lib/csp";
import { isSameOrigin } from "@/lib/same-origin";
import { supabaseConfig } from "@/lib/env";
import { SESSION_COOKIE, sessionCookieOptions } from "@/lib/supabase/cookies";

/**
 * Refreshes an expiring session and redirects early. Pages and actions still check the user
 * themselves (lib/auth/session), and the API and database check again.
 */
export async function proxy(request: NextRequest) {
  const hadSession = request.cookies.getAll().some((c) => c.name.startsWith(SESSION_COOKIE));
  const { url, publishableKey } = supabaseConfig();
  // Only this site's own pages may change anything through /api with the visitor's cookie.
  if (!["GET", "HEAD"].includes(request.method) && request.nextUrl.pathname.startsWith("/api/")) {
    if (!isSameOrigin(request)) {
      return NextResponse.json({ error: { code: "forbidden" } }, { status: 403 });
    }
  }

  // Next.js reads the nonce from the policy on the request and puts it on its own scripts.
  const policy = contentSecurityPolicy(newNonce(), process.env.NODE_ENV !== "production");
  request.headers.set("content-security-policy", policy);
  let response = NextResponse.next({ request });
  response.headers.set("Content-Security-Policy", policy);

  const supabase = createServerClient(url, publishableKey, {
    cookieOptions: sessionCookieOptions,
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(toSet, headers) {
        toSet.forEach(({ name, value }) => request.cookies.set(name, value));
        response = NextResponse.next({ request });
        response.headers.set("Content-Security-Policy", policy);
        toSet.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
        Object.entries(headers ?? {}).forEach(([key, value]) => response.headers.set(key, value));
      },
    },
  });

  // Nothing may run between creating the client and this call.
  const { data } = await supabase.auth.getClaims();

  // Server Actions (POST) redirect themselves; a proxy redirect would break their protocol.
  if (request.method !== "GET" && request.method !== "HEAD") return response;

  const { pathname, search } = request.nextUrl;
  const target = redirectFor(pathname, search, Boolean(data?.claims), hadSession);
  if (!target) return response;

  const redirect = NextResponse.redirect(new URL(target, request.url));
  response.cookies.getAll().forEach((cookie) => redirect.cookies.set(cookie));
  redirect.headers.set("Cache-Control", "private, no-store");
  return redirect;
}

export const config = {
  // Uploads stay out: the proxy would buffer the whole file and cut it off at 10 MB.
  // That route checks the session itself.
  matcher: ["/((?!_next/static|_next/image|favicon.ico|api/health|api/uploads).*)"],
};
