import "server-only";

import { cookies } from "next/headers";

import { browserLocale, rememberLocale } from "@/i18n/preference";
import { api } from "@/lib/api";
import { supabaseConfig } from "@/lib/env";
import { inviteOnly } from "@/lib/supabase/beta";
import { isSignInKey } from "@/lib/supabase/cookies";
import type { createClient } from "@/lib/supabase/server";
import type { Profile } from "@dataanalix/shared-types";
import type { Session } from "@supabase/supabase-js";

import { loginWith, signInProblem, type SignInProblem } from "./errors";
import { PROVIDERS, type Provider } from "./providers";

type Supabase = Awaited<ReturnType<typeof createClient>>;

/**
 * Where Supabase sends whoever opens this address. It is asked from here, not from the browser, so
 * that a problem gives a message on the login page instead of a page of raw JSON.
 */
async function leadsTo(address: string | URL): Promise<URL | SignInProblem> {
  const answer = await fetch(address, {
    redirect: "manual",
    cache: "no-store",
    signal: AbortSignal.timeout(10_000),
  }).catch(() => null);
  const location = answer?.headers.get("location");
  if (location) return new URL(location);
  return answer?.status === 400 ? "notSetUp" : "unavailable"; // 400: the provider is not enabled
}

/**
 * Starts signing in: returns the address of the provider, or why there is none. Leaves a one-time
 * key in this browser (a cookie); `finishSignIn` needs it.
 */
export async function beginSignIn(
  supabase: Supabase,
  provider: Provider,
  origin: string,
  queryParams?: Record<string, string>,
): Promise<URL | SignInProblem> {
  const { data } = await supabase.auth.signInWithOAuth({
    provider: PROVIDERS[provider].id,
    options: { redirectTo: `${origin}/auth/callback`, queryParams, skipBrowserRedirect: true },
  });
  return data.url ? leadsTo(data.url) : "unavailable";
}

/**
 * Turns what Supabase answers after the provider into a session, and returns the page to open: the
 * one that was asked for, or the login page with the reason.
 */
export async function finishSignIn(
  supabase: Supabase,
  answer: URLSearchParams,
  next: string,
): Promise<string> {
  // The code works only together with the key left in the browser that started, so a link
  // prepared by someone else cannot sign a visitor in to that person's account.
  const code = answer.get("code");
  const result = code ? await supabase.auth.exchangeCodeForSession(code) : null;
  const store = await cookies();
  for (const { name } of store.getAll()) if (isSignInKey(name)) store.delete(name);

  if (!result) return loginWith(signInProblem(answer, await inviteOnly(supabase)), next);
  const { data, error } = result;
  if (error) return loginWith(error.status ? "failed" : "unavailable", next);
  return welcome(data.session, next);
}

/** What follows every successful sign-in: the account's language, then the page asked for. */
export async function welcome(session: Session, next: string): Promise<string> {
  // A new account starts in the language of this browser; an older one brings its own.
  const { user, access_token: token } = session;
  const age = Date.parse(user.last_sign_in_at ?? user.created_at) - Date.parse(user.created_at);
  const profile =
    age < 60_000
      ? await api<Profile>("/me", { token, method: "PATCH", body: { locale: await browserLocale() } })
      : await api<Profile>("/me", { token });
  if (profile.ok) await rememberLocale(profile.data.locale);
  return next;
}

/**
 * Signs in the person a Telegram code belongs to. To Supabase our API is a sign-in service like
 * Google: it would send the browser there, and the service would send it back with the grant. Both
 * trips are made from here, so the visitor stays on our page. Returns the page to open.
 */
export async function signInWithGrant(
  supabase: Supabase,
  grant: string,
  origin: string,
  next: string,
): Promise<string> {
  const service = await beginSignIn(supabase, "telegram", origin);
  if (typeof service === "string") return loginWith(service, next);

  const back = new URL("/auth/v1/callback", supabaseConfig().url);
  back.searchParams.set("code", grant);
  back.searchParams.set("state", service.searchParams.get("state") ?? "");
  const answer = await leadsTo(back);
  if (typeof answer === "string") {
    return loginWith(answer === "unavailable" ? answer : "failed", next);
  }
  return finishSignIn(supabase, answer.searchParams, next);
}
