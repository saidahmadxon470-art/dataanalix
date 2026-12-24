import "server-only";

import { cookies } from "next/headers";

import { safeNext } from "./routes";

/**
 * The page to open after signing in with Google. Kept in a cookie, not in the return address,
 * because Google is shown the return address.
 */
const COOKIE = "dataanalix-next";
const PATH = "/auth";

export async function rememberNextPage(value: unknown): Promise<string> {
  const next = safeNext(value);
  (await cookies()).set(COOKIE, next, {
    path: PATH,
    sameSite: "lax",
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    maxAge: 60 * 15,
  });
  return next;
}

export async function takeNextPage(): Promise<string> {
  const store = await cookies();
  const next = safeNext(store.get(COOKIE)?.value);
  store.delete({ name: COOKIE, path: PATH });
  return next;
}
