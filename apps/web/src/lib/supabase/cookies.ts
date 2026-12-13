/**
 * Session cookie settings. There is no Supabase client in the browser, so scripts never need
 * to read these cookies: `httpOnly` keeps the tokens out of reach of any injected script.
 * A fixed name avoids clashing with other Supabase apps on the same host.
 */
export const SESSION_COOKIE = "dataanalix-auth";

export const sessionCookieOptions = {
  name: SESSION_COOKIE,
  path: "/",
  sameSite: "lax" as const,
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
};
