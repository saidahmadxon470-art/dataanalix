"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import { field, nameProblem } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";
import { isUuid } from "@/lib/format";

// The API decides who owns a project; an id that is not the caller's gets "not found".

export async function updateProject(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const id = field(form, "projectId");
  const name = field(form, "projectName").trim();
  const description = field(form, "description").trim();
  const values = { projectName: name, description };
  if (!isUuid(id)) return { error: "notFound", values };
  if (nameProblem(name)) return { error: "invalidTitle", values };

  const result = await api(`/projects/${id}`, {
    method: "PATCH",
    body: { name, description: description.slice(0, 2000) || null },
  });
  if (!result.ok) return { error: apiErrorKey(result.code), values };

  revalidatePath("/", "layout");
  redirect(`/projects/${id}`);
}

export async function deleteProject(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const id = field(form, "projectId");
  if (!isUuid(id)) return { error: "notFound" };

  const result = await api(`/projects/${id}`, { method: "DELETE" });
  if (!result.ok) return { error: apiErrorKey(result.code) };

  revalidatePath("/", "layout");
  redirect("/projects");
}
