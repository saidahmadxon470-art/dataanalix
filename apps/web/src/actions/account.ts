"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { field, nameProblem } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";
import { isUuid } from "@/lib/format";
import { dictionaries, isLocale } from "@/lib/i18n/dictionaries";
import { getDictionary, saveLocale } from "@/lib/i18n/server";
import type { Page, Project, Workspace } from "@dataanalix/shared-types";

// No action accepts a user id: the API takes identity from the access token, and it refuses
// a workspace id that belongs to someone else.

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
  const name = field(form, "workspaceName").trim();
  const values = { workspaceName: name };
  if (nameProblem(name)) return { error: t.errors.invalidWorkspace, values };

  const result = await api("/workspaces", { method: "POST", body: { name } });
  if (!result.ok) return { error: t.errors.unavailable, values };

  revalidatePath("/", "layout");
  return {};
}

/** The chosen workspace, else the newest one, else a first one made now. */
async function workspaceFor(chosen: string, fallbackName: string): Promise<string | null> {
  if (isUuid(chosen)) return chosen;
  const existing = await api<Page<Workspace>>("/workspaces?limit=1");
  if (!existing.ok) return null;
  if (existing.data.items[0]) return existing.data.items[0].id;
  const created = await api<Workspace>("/workspaces", {
    method: "POST",
    body: { name: fallbackName },
  });
  return created.ok ? created.data.id : null;
}

export async function createProject(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const t = await getDictionary();
  const name = field(form, "projectName").trim();
  const description = field(form, "description").trim();
  const values = { projectName: name, description };
  if (nameProblem(name)) return { error: t.errors.invalidWorkspace, values };

  const workspaceId = await workspaceFor(field(form, "workspaceId"), t.fields.workspace);
  if (!workspaceId) return { error: t.errors.unavailable, values };
  const result = await api<Project>(`/workspaces/${workspaceId}/projects`, {
    method: "POST",
    body: { name, description: description.slice(0, 2000) || null },
  });
  if (!result.ok) return { error: t.errors.unavailable, values };

  revalidatePath("/", "layout");
  redirect(`/projects/${result.data.id}`);
}
