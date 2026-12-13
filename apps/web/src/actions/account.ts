"use server";

import { revalidatePath } from "next/cache";

import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { field, nameProblem } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";
import { dictionaries, isLocale } from "@/lib/i18n/dictionaries";
import { getDictionary, saveLocale } from "@/lib/i18n/server";

// No action accepts a user id: the API takes identity from the access token.

export async function updateProfile(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const t = await getDictionary();
  const fullName = field(form, "fullName").trim();
  const locale = field(form, "locale");
  const values = { fullName, locale };
  if (nameProblem(fullName) || !isLocale(locale)) return { error: t.errors.invalidName, values };

  const result = await api("/me", { method: "PATCH", body: { full_name: fullName, locale } });
  if (!result.ok) return { error: t.errors.unavailable, values };

  await saveLocale(locale);
  revalidatePath("/", "layout");
  return { message: dictionaries[locale].profile.saved, values };
}

export async function createWorkspace(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const t = await getDictionary();
  const name = field(form, "name").trim();
  if (nameProblem(name)) return { error: t.errors.invalidWorkspace, values: { name } };

  const result = await api("/workspaces", { method: "POST", body: { name } });
  if (!result.ok) return { error: t.errors.unavailable, values: { name } };

  revalidatePath("/dashboard");
  return {};
}
