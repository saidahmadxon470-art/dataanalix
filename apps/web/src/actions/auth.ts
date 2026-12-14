"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { api } from "@/lib/api";
import { authErrorKey } from "@/lib/auth/errors";
import {
  createRecoveryTicket,
  RECOVERY_COOKIE,
  RECOVERY_WINDOW_SECONDS,
} from "@/lib/auth/recovery";
import { safeNext } from "@/lib/auth/routes";
import { canSetNewPassword, requireUser } from "@/lib/auth/session";
import { emailProblem, field, nameProblem, passwordProblem } from "@/lib/auth/validation";
import { cookieSecret } from "@/lib/env";
import { getDictionary, getLocale, saveLocale } from "@/lib/i18n/server";
import { createClient } from "@/lib/supabase/server";
import type { FormState } from "@/lib/form-state";
import type { Profile } from "@dataanalix/shared-types";

// The address being confirmed is kept in a cookie so it never appears in a URL or a log.
const PENDING_EMAIL = "dataanalix-pending-email";

async function rememberPendingEmail(email: string) {
  (await cookies()).set(PENDING_EMAIL, email, {
    path: "/",
    sameSite: "lax",
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    maxAge: 60 * 60,
  });
}

async function applyProfileLanguage(token: string) {
  const profile = await api<Profile>("/me", { token });
  if (profile.ok) await saveLocale(profile.data.locale);
}

export async function signUp(_: FormState, form: FormData): Promise<FormState> {
  const t = await getDictionary();
  const fullName = field(form, "fullName").trim();
  const email = field(form, "email").trim();
  const password = field(form, "password");
  const values = { fullName, email };

  const problem =
    nameProblem(fullName) ??
    emailProblem(email) ??
    passwordProblem(password, field(form, "confirmPassword"));
  if (problem) return { error: t.errors[problem], values };

  const supabase = await createClient();
  const { error } = await supabase.auth.signUp({
    email,
    password,
    options: { data: { full_name: fullName, locale: await getLocale() } },
  });
  // An existing account gets the same answer as a new one.
  if (error && error.code !== "user_already_exists") {
    return { error: t.errors[authErrorKey(error)], values };
  }
  await rememberPendingEmail(email);
  redirect("/verify-email");
}

export async function logIn(_: FormState, form: FormData): Promise<FormState> {
  const t = await getDictionary();
  const email = field(form, "email").trim();
  const password = field(form, "password");
  const values = { email };
  if (emailProblem(email) || !password) return { error: t.errors.invalidCredentials, values };

  const supabase = await createClient();
  const { data, error } = await supabase.auth.signInWithPassword({ email, password });
  if (error) {
    if (error.code !== "email_not_confirmed") {
      return { error: t.errors[authErrorKey(error)], values };
    }
    await rememberPendingEmail(email);
    redirect("/verify-email?reason=unconfirmed");
  }
  await applyProfileLanguage(data.session.access_token);
  redirect(safeNext(field(form, "next")));
}

export async function logOut() {
  const supabase = await createClient();
  // Ends this device's session; other devices stay signed in.
  await supabase.auth.signOut({ scope: "local" });
  redirect("/login?reason=signedout");
}

export async function resendVerification(_: FormState, form: FormData): Promise<FormState> {
  const t = await getDictionary();
  const stored = (await cookies()).get(PENDING_EMAIL)?.value;
  const email = stored || field(form, "email").trim();
  if (emailProblem(email)) return { error: t.errors.invalidEmail };

  const supabase = await createClient();
  const { error } = await supabase.auth.resend({ type: "signup", email });
  if (error && ["rateLimit", "unavailable"].includes(authErrorKey(error))) {
    return { error: t.errors[authErrorKey(error)] };
  }
  return { message: t.verify.resent };
}

export async function forgotPassword(_: FormState, form: FormData): Promise<FormState> {
  const t = await getDictionary();
  const email = field(form, "email").trim();
  const problem = emailProblem(email);
  if (problem) return { error: t.errors[problem], values: { email } };

  const supabase = await createClient();
  const { error } = await supabase.auth.resetPasswordForEmail(email);
  // Only report problems that do not depend on whether the account exists.
  if (error && authErrorKey(error) === "unavailable") return { error: t.errors.unavailable };
  return { message: t.forgot.sent };
}

/** From settings: a signed-in user proves access to their mailbox to change the password. */
export async function requestPasswordChange(): Promise<FormState> {
  const user = await requireUser();
  const t = await getDictionary();
  const supabase = await createClient();
  const { error } = await supabase.auth.resetPasswordForEmail(user.email);
  if (error) return { error: t.errors[authErrorKey(error)] };
  return { message: t.settings.passwordSent };
}

/** Run by a button press, so a mail scanner that only opens the link does not use it up. */
export async function confirmEmail(_: FormState, form: FormData): Promise<FormState> {
  const t = await getDictionary();
  const type = field(form, "type");
  const tokenHash = field(form, "token_hash");
  if ((type !== "email" && type !== "recovery") || !tokenHash) {
    return { error: t.errors.linkInvalid };
  }

  const supabase = await createClient();
  const { data, error } = await supabase.auth.verifyOtp({ type, token_hash: tokenHash });
  if (error || !data.session) {
    return { error: t.errors[error ? authErrorKey(error) : "linkInvalid"] };
  }
  (await cookies()).delete(PENDING_EMAIL);
  if (type === "recovery") {
    const { data: verified } = await supabase.auth.getClaims(data.session.access_token);
    const sessionId = String(verified?.claims.session_id ?? "");
    (await cookies()).set(RECOVERY_COOKIE, createRecoveryTicket(sessionId, cookieSecret()), {
      path: "/",
      sameSite: "lax",
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      maxAge: RECOVERY_WINDOW_SECONDS,
    });
    redirect("/reset-password");
  }
  await applyProfileLanguage(data.session.access_token);
  redirect("/dashboard");
}

export async function resetPassword(_: FormState, form: FormData): Promise<FormState> {
  const t = await getDictionary();
  const user = await requireUser();
  if (!(await canSetNewPassword(user))) return { error: t.reset.needLink };

  const password = field(form, "password");
  const problem = passwordProblem(password, field(form, "confirmPassword"));
  if (problem) return { error: t.errors[problem] };

  const supabase = await createClient();
  const { error } = await supabase.auth.updateUser({ password });
  if (error) return { error: t.errors[authErrorKey(error)] };

  // Whoever else had a session (perhaps the reason for the reset) is signed out.
  await supabase.auth.signOut({ scope: "others" });
  (await cookies()).delete(RECOVERY_COOKIE);
  redirect("/dashboard?notice=password-updated");
}
