"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";

import { apiErrorKey } from "@/lib/api-errors";
import { loginWith } from "@/lib/auth/errors";
import { safeNext } from "@/lib/auth/routes";
import { signInWithGrant } from "@/lib/auth/sign-in";
import { checkTelegramCode } from "@/lib/auth/telegram";
import { field } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";
import { siteOrigin } from "@/lib/site-origin";
import { createClient } from "@/lib/supabase/server";

/** The code from the Telegram bot. Signing in with Google is not an action: see /auth/google. */
export async function signInWithCode(_: FormState, form: FormData): Promise<FormState> {
  const typed = field(form, "code");
  const code = typed.replace(/\D/g, ""); // people paste "123 456"
  if (code.length !== 6) return { error: "codeWrong", values: { code: typed } };

  const next = safeNext(field(form, "next"));
  const checked = await checkTelegramCode(code);
  if (!checked) redirect(loginWith("failed", next));
  if (!checked.ok) return { error: apiErrorKey(checked.code), values: { code: typed } };
  const origin = siteOrigin(await headers());
  redirect(await signInWithGrant(await createClient(), checked.data.grant, origin, next));
}

export async function logOut() {
  const supabase = await createClient();
  // Ends this device's session; other devices stay signed in.
  await supabase.auth.signOut({ scope: "local" });
  redirect("/login?reason=signedout");
}
