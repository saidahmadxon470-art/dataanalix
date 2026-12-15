"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import { field, nameProblem } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";
import { isUuid } from "@/lib/format";

export async function deleteDataset(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const id = field(form, "datasetId");
  if (!isUuid(id)) return { error: "notFound" };

  // Someone else's id gets "not found": the API decides, not this form.
  const result = await api(`/datasets/${id}`, { method: "DELETE" });
  if (!result.ok) return { error: apiErrorKey(result.code) };

  revalidatePath("/", "layout");
  redirect("/datasets");
}

export async function renameDataset(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const id = field(form, "datasetId");
  const name = field(form, "datasetName").trim();
  const values = { datasetName: name };
  if (!isUuid(id)) return { error: "notFound", values };
  if (nameProblem(name)) return { error: "invalidTitle", values };

  const result = await api(`/datasets/${id}`, { method: "PATCH", body: { name } });
  if (!result.ok) return { error: apiErrorKey(result.code), values };

  revalidatePath("/", "layout");
  redirect(`/datasets/${id}`);
}
