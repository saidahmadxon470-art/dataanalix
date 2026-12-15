"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import { field } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";
import { isUuid } from "@/lib/format";
import type { KnowledgeEntryDetail, KnowledgeSource } from "@dataanalix/shared-types";

/*
 * Every action asks the API, which decides who may do what: a knowledge administrator is a row in
 * the database that no page and no request can add. The checks here only keep a form tidy.
 */

const tags = (text: string) =>
  text
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean)
    .slice(0, 12);

const optional = (text: string) => (text.trim() === "" ? null : text.trim());

function contentFrom(form: FormData) {
  return {
    category: field(form, "category"),
    topic: field(form, "topic").trim(),
    tags: tags(field(form, "tags")),
    difficulty: field(form, "difficulty"),
    title: field(form, "title").trim(),
    summary: field(form, "summary").trim(),
    body: field(form, "body").trim(),
    source_id: isUuid(field(form, "source_id")) ? field(form, "source_id") : null,
    source_ref: optional(field(form, "source_ref")),
    change_note: optional(field(form, "change_note")),
  };
}

const kept = (form: FormData) =>
  Object.fromEntries([...form.entries()].filter(([, v]) => typeof v === "string")) as Record<
    string,
    string
  >;

export async function createSource(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const values = kept(form);
  const result = await api<KnowledgeSource>("/knowledge/sources", {
    method: "POST",
    body: {
      name: field(form, "name").trim(),
      kind: field(form, "kind"),
      language: field(form, "language"),
      url: optional(field(form, "url")),
      author: optional(field(form, "author")),
      license: optional(field(form, "license")),
      usage_restrictions: optional(field(form, "usage_restrictions")),
      published_on: optional(field(form, "published_on")),
      retrieved_on: optional(field(form, "retrieved_on")),
    },
  });
  if (!result.ok) return { error: apiErrorKey(result.code), values };
  revalidatePath("/knowledge", "layout");
  return { message: "saved" };
}

export async function createEntry(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const values = kept(form);
  const result = await api<KnowledgeEntryDetail>("/knowledge/entries", {
    method: "POST",
    body: {
      ...contentFrom(form),
      slug: field(form, "slug").trim().toLowerCase(),
      language: field(form, "language"),
      scope: "public",
    },
  });
  if (!result.ok) return { error: apiErrorKey(result.code), values };
  revalidatePath("/knowledge", "layout");
  redirect(`/knowledge/${result.data.entry.id}`);
}

export async function createVersion(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const values = kept(form);
  const entry = field(form, "entryId");
  if (!isUuid(entry)) return { error: "notFound", values };
  const result = await api<KnowledgeEntryDetail>(`/knowledge/entries/${entry}/versions`, {
    method: "POST",
    body: contentFrom(form),
  });
  if (!result.ok) return { error: apiErrorKey(result.code), values };
  revalidatePath("/knowledge", "layout");
  return { message: "saved" };
}

const STEPS = ["submit", "withdraw", "approve", "reject"] as const;

/** One step of the review workflow for one version. */
export async function reviewVersion(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const step = field(form, "step");
  const version = field(form, "versionId");
  if (!isUuid(version) || !(STEPS as readonly string[]).includes(step)) {
    return { error: "notFound" };
  }
  const note = optional(field(form, "note"));
  const result = await api<KnowledgeEntryDetail>(`/knowledge/versions/${version}/${step}`, {
    method: "POST",
    body: step === "approve" || step === "reject" ? { note } : undefined,
  });
  if (!result.ok) return { error: apiErrorKey(result.code), values: { note: note ?? "" } };
  revalidatePath("/knowledge", "layout");
  return { message: "saved" };
}

export async function archiveEntry(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const entry = field(form, "entryId");
  if (!isUuid(entry)) return { error: "notFound" };
  const result = await api<null>(`/knowledge/entries/${entry}/archive`, { method: "POST" });
  if (!result.ok) return { error: apiErrorKey(result.code) };
  revalidatePath("/knowledge", "layout");
  return { message: "saved" };
}
