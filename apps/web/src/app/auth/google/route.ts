import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";

import { loginWith } from "@/lib/auth/errors";
import { googleAddress, googleClient } from "@/lib/auth/google";
import { rememberNextPage } from "@/lib/auth/next-page";
import { beginSignIn } from "@/lib/auth/sign-in";
import { siteOrigin } from "@/lib/site-origin";
import { createClient } from "@/lib/supabase/server";

/**
 * Sends the visitor to Google. Opened by a plain link: a form that ends on another site is blocked
 * by our own Content-Security-Policy (form-action).
 */
export async function GET(request: NextRequest) {
  const next = await rememberNextPage(request.nextUrl.searchParams.get("next"));
  const origin = siteOrigin(request.headers);
  const client = googleClient();
  if (client) redirect(await googleAddress(client.id, origin));
  const google = await beginSignIn(await createClient(), "google", origin, {
    // Always let people choose the account. Otherwise Google silently reuses the last one, and
    // someone who picked the wrong account could never pick another.
    prompt: "select_account",
  });
  redirect(typeof google === "string" ? loginWith(google, next) : google.href);
}
