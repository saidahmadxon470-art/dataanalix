"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getLocale } from "next-intl/server";

import { isLocale } from "@/i18n/config";
import { rememberLocale } from "@/i18n/preference";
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
import { inviteOnly } from "@/lib/supabase/beta";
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
  if (profile.ok && isLocale(profile.data.locale)) await rememberLocale(profile.data.locale);
}

export async function signUp(_: FormState, form: FormData): Promise<FormState> {
  const fullName = field(form, "fullName").trim();
  const email = field(form, "email").trim();
  const password = field(form, "password");
  const values = { fullName, email };

  const problem =
    nameProblem(fullName) ??
    emailProblem(email) ??
    passwordProblem(password, field(form, "confirmPassword"));
  if (problem) return { error: problem, values };

  const supabase = await createClient();
  const { error } = await supabase.auth.signUp({
    email,
    password,
    options: { data: { full_name: fullName, locale: await getLocale() } },
  });
  // An existing account gets the same answer as a new one.
  if (error && error.code !== "user_already_exists") {
    // The database refuses an address that is not invited (or when the beta is full), and
    // Supabase reports that only as a server error.
    if ((error.status ?? 0) >= 500 && (await inviteOnly(supabase))) {
      return { error: "betaClosed", values };
    }
    return { error: authErrorKey(error), values };
  }
  await rememberPendingEmail(email);
  redirect("/verify-email");
}

export async function logIn(_: FormState, form: FormData): Promise<FormState> {
  const email = field(form, "email").trim();
  const password = field(form, "password");
  const values = { email };
  if (emailProblem(email) || !password) return { error: "invalidCredentials", values };

  const supabase = await createClient();
  const { data, error } = await supabase.auth.signInWithPassword({ email, password });
  if (error) {
    if (error.code !== "email_not_confirmed") {
      return { error: authErrorKey(error), values };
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
  const stored = (await cookies()).get(PENDING_EMAIL)?.value;
  const email = stored || field(form, "email").trim();
  if (emailProblem(email)) return { error: "invalidEmail" };

  const supabase = await createClient();
  const { error } = await supabase.auth.resend({ type: "signup", email });
  if (error && ["rateLimit", "unavailable"].includes(authErrorKey(error))) {
    return { error: authErrorKey(error) };
  }
  return { message: "verificationResent" };
}

export async function forgotPassword(_: FormState, form: FormData): Promise<FormState> {
  const email = field(form, "email").trim();
  const problem = emailProblem(email);
  if (problem) return { error: problem, values: { email } };

  const supabase = await createClient();
  const { error } = await supabase.auth.resetPasswordForEmail(email);
  // Only report problems that do not depend on whether the account exists.
  if (error && authErrorKey(error) === "unavailable") return { error: "unavailable" };
  return { message: "resetSent" };
}

/** From settings: a signed-in user proves access to their mailbox to change the password. */
export async function requestPasswordChange(): Promise<FormState> {
  const user = await requireUser();
  const supabase = await createClient();
  const { error } = await supabase.auth.resetPasswordForEmail(user.email);
  if (error) return { error: authErrorKey(error) };
  await api("/me/events", { method: "POST", body: { event: "password_change_requested" } });
  return { message: "passwordLinkSent" };
}

/** Run by a button press, so a mail scanner that only opens the link does not use it up. */
export async function confirmEmail(_: FormState, form: FormData): Promise<FormState> {
  const type = field(form, "type");
  const tokenHash = field(form, "token_hash");
  if ((type !== "email" && type !== "recovery") || !tokenHash) {
    return { error: "linkInvalid" };
  }

  const supabase = await createClient();
  const { data, error } = await supabase.auth.verifyOtp({ type, token_hash: tokenHash });
  if (error || !data.session) {
    return { error: error ? authErrorKey(error) : "linkInvalid" };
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
  const user = await requireUser();
  if (!(await canSetNewPassword(user))) return { error: "needResetLink" };

  const password = field(form, "password");
  const problem = passwordProblem(password, field(form, "confirmPassword"));
  if (problem) return { error: problem };

  const supabase = await createClient();
  const { error } = await supabase.auth.updateUser({ password });
  if (error) return { error: authErrorKey(error) };

  // Whoever else had a session (perhaps the reason for the reset) is signed out.
  await supabase.auth.signOut({ scope: "others" });
  (await cookies()).delete(RECOVERY_COOKIE);
  redirect("/dashboard?notice=password-updated");
}
