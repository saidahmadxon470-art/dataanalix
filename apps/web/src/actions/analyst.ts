"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import { field } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";
import { isUuid } from "@/lib/format";
import type { AnalystExchange } from "@dataanalix/shared-types";

const MAX_QUESTION = 1000;

/**
 * Asks one question, in a new conversation (a dataset is given, and perhaps the sheet that was
 * looked at) or an existing one. The API does the work and saves the exchange only when it
 * succeeded, so on any failure nothing has been stored and the form keeps what was filled in for
 * another try.
 */
export async function askAnalyst(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const question = field(form, "question").trim();
  const conversation = field(form, "conversationId");
  const dataset = field(form, "datasetId");
  const sheet = field(form, "sheet");
  const review = field(form, "review") === "on";
  const values = { question, datasetId: dataset, review: review ? "on" : "" };
  if (question.length === 0 || question.length > MAX_QUESTION) {
    return { error: "analystBadQuestion", values };
  }

  let result;
  if (conversation) {
    if (!isUuid(conversation)) return { error: "notFound", values };
    result = await api<AnalystExchange>(`/conversations/${conversation}/messages`, {
      method: "POST",
      body: { question, review },
      timeout: 120_000,
    });
  } else {
    if (!isUuid(dataset)) return { error: "invalidValue", values };
    result = await api<AnalystExchange>("/conversations", {
      method: "POST",
      body: {
        dataset_id: dataset,
        question,
        review,
        ...(/^\d{1,2}$/.test(sheet) && { sheet: Number(sheet) }),
      },
      timeout: 120_000,
    });
  }
  if (!result.ok) return { error: apiErrorKey(result.code), values };

  revalidatePath("/analyst", "layout");
  redirect(`/analyst/${result.data.conversation.id}`);
}

/**
 * Runs a plan the user has reviewed. The API checks it again and runs it once. A plan that asked
 * about names comes with what was picked for each: the position among the names that were offered.
 */
export async function confirmPlan(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const conversation = field(form, "conversationId");
  const message = field(form, "messageId");
  if (!isUuid(conversation) || !isUuid(message)) return { error: "notFound" };
  const values: Record<string, string> = {};
  for (let n = 0; form.has(`pick${n}`); n++) values[`pick${n}`] = field(form, `pick${n}`);
  const result = await api<AnalystExchange>(
    `/conversations/${conversation}/plans/${message}/run`,
    { method: "POST", body: { picks: Object.values(values).map(Number) }, timeout: 120_000 },
  );
  if (!result.ok) return { error: apiErrorKey(result.code), values };
  revalidatePath("/analyst", "layout");
  redirect(`/analyst/${conversation}`);
}

/** Checks a stored run again from the file and records a new verification (changes nothing else). */
export async function verifyRun(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const id = field(form, "runId");
  if (!isUuid(id)) return { error: "notFound" };
  const result = await api(`/analysis-runs/${id}/verify`, { method: "POST", timeout: 120_000 });
  if (!result.ok) return { error: apiErrorKey(result.code) };
  revalidatePath(`/history/${id}`);
  return {};
}

export async function deleteConversation(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const id = field(form, "conversationId");
  if (!isUuid(id)) return { error: "notFound" };
  const result = await api(`/conversations/${id}`, { method: "DELETE" });
  if (!result.ok) return { error: apiErrorKey(result.code) };
  revalidatePath("/analyst", "layout");
  redirect("/analyst");
}
