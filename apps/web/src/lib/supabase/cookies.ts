/**
 * Session cookie settings. There is no Supabase client in the browser, so scripts never need
 * to read these cookies: `httpOnly` keeps the tokens out of reach of any injected script.
 * A fixed name avoids clashing with other Supabase apps on the same host.
 */
export const SESSION_COOKIE = "dataanalix-auth";

/**
 * Whether the browser holds a session, current or expired. Starting to sign in leaves a cookie
 * of a similar name (the one-time key of that attempt), which is not a session.
 */
export const hasSessionCookie = (cookies: { name: string }[]) =>
  cookies.some(({ name }) => name === SESSION_COOKIE || name.startsWith(`${SESSION_COOKIE}.`));

/** The one-time key of an attempt to sign in. The library keeps those of the last five. */
export const isSignInKey = (name: string) =>
  name.startsWith(`${SESSION_COOKIE}-`) && name.endsWith("-code-verifier");

export const sessionCookieOptions = {
  name: SESSION_COOKIE,
  path: "/",
  sameSite: "lax" as const,
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
};
