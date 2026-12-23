/** Which pages need a session. Pure functions, so the rules can be tested directly. */

const PROTECTED = [
  "/dashboard",
  "/projects",
  "/datasets",
  "/charts",
  "/analyst",
  "/history",
  "/settings",
  "/help",
  "/feedback",
  "/workspaces",
  "/profile",
  "/reset-password",
];
const GUEST_ONLY = ["/login", "/signup", "/forgot-password", "/verify-email"];
const HOME = "/dashboard";

const matches = (pathname: string, routes: string[]) =>
  routes.some((route) => pathname === route || pathname.startsWith(`${route}/`));

/** Only paths on this site may be used after sign-in, never another address. */
export function safeNext(value: unknown): string {
  if (typeof value !== "string" || !value.startsWith("/") || /[\\\u0000-\u001f]/.test(value)) {
    return HOME;
  }
  const url = new URL(value, "http://site.invalid");
  return url.origin === "http://site.invalid" ? url.pathname + url.search : HOME;
}

export function redirectFor(
  pathname: string,
  search: string,
  signedIn: boolean,
  hadSession: boolean,
): string | null {
  if (!signedIn && matches(pathname, PROTECTED)) {
    const params = new URLSearchParams();
    if (pathname !== "/reset-password") params.set("next", pathname + search);
    if (hadSession) params.set("reason", "expired");
    return params.size ? `/login?${params}` : "/login";
  }
  return signedIn && matches(pathname, GUEST_ONLY) ? HOME : null;
}
