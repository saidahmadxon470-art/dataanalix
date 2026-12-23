"use server";

import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import { field } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";

export async function sendFeedback(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const category = field(form, "category");
  const message = field(form, "message").trim();
  const values = { category, message };
  if (!message) return { error: "feedbackEmpty", values };

  const result = await api("/feedback", {
    method: "POST",
    body: { category, message, may_contact: field(form, "mayContact") === "yes" },
  });
  if (!result.ok) return { error: apiErrorKey(result.code), values };
  return { message: "feedbackSent" };
}
