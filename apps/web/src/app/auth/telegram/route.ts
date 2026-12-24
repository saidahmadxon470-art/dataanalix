import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";

import { loginWith } from "@/lib/auth/errors";
import { safeNext } from "@/lib/auth/routes";
import { beginSignIn } from "@/lib/auth/sign-in";
import { giveBrowserSecret } from "@/lib/auth/telegram";
import { siteOrigin } from "@/lib/site-origin";
import { createClient } from "@/lib/supabase/server";

/** Opens the page for a Telegram code. That page cannot set the cookie it needs, so this does. */
export async function GET(request: NextRequest) {
  const next = safeNext(request.nextUrl.searchParams.get("next"));
  // Supabase is asked first, so that nobody fetches a code that could not sign them in.
  const service = await beginSignIn(await createClient(), "telegram", siteOrigin(request.headers));
  if (typeof service === "string") redirect(loginWith(service, next));
  await giveBrowserSecret();
  redirect(`/login/telegram?${new URLSearchParams({ next })}`);
}
