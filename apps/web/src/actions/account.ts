"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { isLocale } from "@/i18n/config";
import { rememberLocale } from "@/i18n/preference";
import { createClient } from "@/lib/supabase/server";
import { rememberTheme } from "@/lib/theme-server";
import { isTheme } from "@/lib/theme";
import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import { field, nameProblem } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";
import { isUuid } from "@/lib/format";
import type { Page, Project, Workspace } from "@dataanalix/shared-types";

// No action accepts a user id: the API takes identity from the access token, and it refuses
// a workspace id that belongs to someone else.

export async function updateProfile(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const fullName = field(form, "fullName").trim();
  const values = { fullName };
  if (nameProblem(fullName)) return { error: "invalidName", values };

  const result = await api("/me", { method: "PATCH", body: { full_name: fullName } });
  if (!result.ok) return { error: apiErrorKey(result.code), values };

  revalidatePath("/", "layout");
  return { message: "saved", values };
}

/** Language and theme. Both are saved on the account, so they follow the user to every device. */
export async function updatePreferences(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const locale = field(form, "locale");
  const theme = field(form, "theme");
  const values = { locale, theme };
  if (!isLocale(locale) || !isTheme(theme)) return { error: "invalidValue", values };

  const result = await api("/me", { method: "PATCH", body: { locale, theme } });
  if (!result.ok) return { error: apiErrorKey(result.code), values };

  await rememberLocale(locale);
  await rememberTheme(theme);
  revalidatePath("/", "layout");
  return { message: "saved", values };
}

/** Preferences only: nothing is sent yet (see docs/settings.md). */
export async function updateNotifications(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const result = await api("/me", {
    method: "PATCH",
    body: {
      notify_product: form.get("notifyProduct") === "on",
      notify_usage: form.get("notifyUsage") === "on",
    },
  });
  if (!result.ok) return { error: apiErrorKey(result.code) };
  revalidatePath("/settings");
  return { message: "saved" };
}

/** Ends every session except this one. Supabase Auth does it; the API only keeps the record. */
export async function signOutOtherDevices(): Promise<FormState> {
  await requireUser();
  const supabase = await createClient();
  const { error } = await supabase.auth.signOut({ scope: "others" });
  if (error) return { error: "generic" };
  await api("/me/events", { method: "POST", body: { event: "other_sessions_signed_out" } });
  revalidatePath("/settings");
  return { message: "otherSessionsEnded" };
}

/** Irreversible. The API checks what was typed (settings page: DELETE_WORD). */
export async function deleteAccount(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const result = await api("/me/deletion", {
    method: "POST",
    body: { confirmation: field(form, "confirmation") },
    timeout: 120_000,
  });
  if (!result.ok) return { error: apiErrorKey(result.code) };

  const supabase = await createClient();
  await supabase.auth.signOut({ scope: "local" }); // the account is gone; clear this browser
  redirect("/login?reason=deleted");
}

export async function createWorkspace(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const name = field(form, "workspaceName").trim();
  const values = { workspaceName: name };
  if (nameProblem(name)) return { error: "invalidTitle", values };

  const result = await api("/workspaces", { method: "POST", body: { name } });
  if (!result.ok) return { error: apiErrorKey(result.code), values };

  revalidatePath("/", "layout");
  return {};
}

/** The chosen workspace, else the newest one, else a first one made now. */
async function workspaceFor(chosen: string) {
  if (isUuid(chosen)) return { ok: true as const, id: chosen };
  const existing = await api<Page<Workspace>>("/workspaces?limit=1");
  if (!existing.ok) return existing;
  if (existing.data.items[0]) return { ok: true as const, id: existing.data.items[0].id };
  // Named in the user's language; from then on it is their own content.
  const t = await getTranslations("projects");
  const created = await api<Workspace>("/workspaces", {
    method: "POST",
    body: { name: t("defaultWorkspace") },
  });
  return created.ok ? { ok: true as const, id: created.data.id } : created;
}

export async function createProject(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const name = field(form, "projectName").trim();
  const description = field(form, "description").trim();
  const values = { projectName: name, description };
  if (nameProblem(name)) return { error: "invalidTitle", values };

  const workspace = await workspaceFor(field(form, "workspaceId"));
  if (!workspace.ok) return { error: apiErrorKey(workspace.code), values };
  const result = await api<Project>(`/workspaces/${workspace.id}/projects`, {
    method: "POST",
    body: { name, description: description.slice(0, 2000) || null },
  });
  if (!result.ok) return { error: apiErrorKey(result.code), values };

  revalidatePath("/", "layout");
  redirect(`/projects/${result.data.id}`);
}
