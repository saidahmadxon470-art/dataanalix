import "server-only";

import { randomBytes } from "node:crypto";
import { getLocale } from "next-intl/server";
import { cookies } from "next/headers";

import { api, type ApiResult } from "@/lib/api";
import type { TelegramGrant, TelegramStart } from "@dataanalix/shared-types";

import type { SignInProblem } from "./errors";

/**
 * A secret of this browser. A code from the bot works only together with it, so the code is of no
 * use to someone who guesses it, or who is told it.
 */
const COOKIE = "dataanalix-telegram";

export async function giveBrowserSecret(): Promise<void> {
  const store = await cookies();
  const held = store.get(COOKIE)?.value ?? "";
  // Kept if there is one: a code may be on its way for it.
  const secret = /^[\w-]{43}$/.test(held) ? held : randomBytes(32).toString("base64url");
  store.set(COOKIE, secret, {
    path: "/",
    sameSite: "lax",
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    maxAge: 60 * 30,
  });
}

/** The link to the bot for this browser, or why there is none. */
export async function telegramStart(): Promise<TelegramStart | SignInProblem> {
  const secret = (await cookies()).get(COOKIE)?.value;
  if (!secret) return "failed"; // the page was opened directly
  const result = await api<TelegramStart>("/auth/telegram/start", {
    token: null,
    method: "POST",
    body: { secret, locale: await getLocale() },
  });
  if (result.ok) return result.data;
  return result.status === 404 ? "notSetUp" : "unavailable";
}

/** Exchanges the right code for a grant that Supabase accepts once. Null: start again. */
export async function checkTelegramCode(code: string): Promise<ApiResult<TelegramGrant> | null> {
  const store = await cookies();
  const secret = store.get(COOKIE)?.value;
  if (!secret) return null; // the page was left open for too long
  const result = await api<TelegramGrant>("/auth/telegram/code", {
    token: null,
    method: "POST",
    body: { secret, code },
  });
  if (result.ok) store.delete(COOKIE);
  return result;
}
