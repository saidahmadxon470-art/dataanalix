import "server-only";

import { createHash, randomBytes } from "node:crypto";
import { cookies } from "next/headers";

import { inviteOnly } from "@/lib/supabase/beta";
import type { createClient } from "@/lib/supabase/server";

import { loginWith, signInProblem } from "./errors";
import { welcome } from "./sign-in";

/**
 * Signing in with Google from our own address, so that Google shows this site's name and not the
 * address of the database. Google hands us a signed identity token, which Supabase checks.
 * Needs GOOGLE_SIGN_IN_HERE=1 and the client's two values; otherwise the flow through Supabase is
 * used (lib/auth/sign-in).
 */
type Supabase = Awaited<ReturnType<typeof createClient>>;

const COOKIE = "dataanalix-google";
const PATH = "/auth";

/** Off until switched on: Google must first know this site's return address. */
export function googleClient(): { id: string; secret: string } | null {
  if (process.env.GOOGLE_SIGN_IN_HERE?.trim() !== "1") return null;
  const id = process.env.GOOGLE_CLIENT_ID?.trim();
  const secret = process.env.GOOGLE_CLIENT_SECRET?.trim();
  return id && secret ? { id, secret } : null;
}

const callback = (origin: string) => `${origin}/auth/google/callback`;

/** Google's page for choosing an account. The one-time values stay in a cookie of this browser. */
export async function googleAddress(clientId: string, origin: string): Promise<string> {
  const state = randomBytes(24).toString("base64url");
  const nonce = randomBytes(24).toString("base64url");
  (await cookies()).set(COOKIE, `${state}.${nonce}`, {
    path: PATH,
    sameSite: "lax",
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    maxAge: 60 * 15,
  });
  const query = new URLSearchParams({
    client_id: clientId,
    redirect_uri: callback(origin),
    response_type: "code",
    scope: "openid email profile",
    state,
    // Google puts the hash into the token; Supabase is given the value and hashes it itself.
    nonce: createHash("sha256").update(nonce).digest("hex"),
    prompt: "select_account",
  });
  return `https://accounts.google.com/o/oauth2/v2/auth?${query}`;
}

/** Turns Google's answer into a session, and returns the page to open. */
export async function finishGoogle(
  supabase: Supabase,
  answer: URLSearchParams,
  origin: string,
  next: string,
): Promise<string> {
  const store = await cookies();
  const [state, nonce] = (store.get(COOKIE)?.value ?? "").split(".");
  store.delete({ name: COOKIE, path: PATH });

  if (answer.get("error") === "access_denied") return loginWith("cancelled", next);
  const client = googleClient();
  const code = answer.get("code");
  // An answer this browser did not ask for must not sign it in.
  if (!client || !code || !state || !nonce || answer.get("state") !== state) {
    return loginWith("failed", next);
  }

  const exchange = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST",
    cache: "no-store",
    signal: AbortSignal.timeout(10_000),
    body: new URLSearchParams({
      client_id: client.id,
      client_secret: client.secret,
      code,
      grant_type: "authorization_code",
      redirect_uri: callback(origin),
    }),
  }).catch(() => null);
  if (!exchange) return loginWith("unavailable", next);
  const tokens = (await exchange.json().catch(() => null)) as { id_token?: string } | null;
  if (!exchange.ok || !tokens?.id_token) return loginWith("failed", next);

  const { data, error } = await supabase.auth.signInWithIdToken({
    provider: "google",
    token: tokens.id_token,
    nonce,
  });
  if (error) {
    if (!error.status) return loginWith("unavailable", next);
    const said = new URLSearchParams({
      error_code: error.code ?? "",
      error_description: error.message,
    });
    return loginWith(signInProblem(said, await inviteOnly(supabase)), next);
  }
  return welcome(data.session, next);
}
