"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import { field } from "@/lib/auth/validation";
import { DEFAULT_LOCALE, isLocale } from "@/i18n/config";
import { isDay } from "@/lib/desk";
import type { FormState } from "@/lib/form-state";
import { isUuid } from "@/lib/format";
import type { Report, ReportCreate } from "@dataanalix/shared-types";

const ROLES = ["date", "amount", "product", "category", "location", "quantity"] as const;
const MAX_TITLE = 120;
// A report is made in one request and may take a while; the API stops it after its own limit.
const REPORT_TIMEOUT_MS = 200_000;

export async function createReport(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const datasetId = field(form, "datasetId");
  if (!isUuid(datasetId)) return { error: "notFound" };

  const columns: Record<string, number | null> = {};
  for (const role of ROLES) {
    const value = field(form, `col_${role}`);
    // "auto" leaves the choice to the API; "none" says the report has no such column.
    if (/^\d+$/.test(value)) columns[role] = Number(value);
    else if (value === "none") columns[role] = null;
  }
  const sheet = field(form, "sheet"); // empty: the API takes the likeliest one
  const title = field(form, "title").trim();
  const wanted = field(form, "language");
  const language = isLocale(wanted) ? wanted : DEFAULT_LOCALE;
  const includeAi = field(form, "includeAi");
  const values = { title, language, includeAi };
  if (title.length > MAX_TITLE) return { error: "invalidTitle", values };
  const [first, last] = [field(form, "first"), field(form, "last")]; // both empty: the whole file
  const days = isDay(first) && isDay(last) && first <= last ? { first, last } : null;
  if (!days && (first || last)) return { error: "reportDays", values };
  const body: ReportCreate = {
    kind: "sales",
    language,
    title: title || null,
    include_ai: includeAi === "on",
    allow_sensitive: field(form, "allowSensitive") === "on",
    confirmed: field(form, "confirmed") === "on",
    ...(/^\d{1,2}$/.test(sheet) ? { sheet: Number(sheet) } : {}),
    ...(field(form, "changed") === "yes" ? { columns } : {}),
    ...days,
  };

  const result = await api<Report>(`/datasets/${datasetId}/reports`, {
    method: "POST",
    body,
    timeout: REPORT_TIMEOUT_MS,
  });
  if (!result.ok) return { error: apiErrorKey(result.code), values };

  revalidatePath("/reports");
  redirect(`/reports/${result.data.id}`);
}

export async function deleteReport(_: FormState, form: FormData): Promise<FormState> {
  await requireUser();
  const id = field(form, "reportId");
  if (!isUuid(id)) return { error: "notFound" };

  const result = await api(`/reports/${id}`, { method: "DELETE" });
  if (!result.ok) return { error: apiErrorKey(result.code) };

  revalidatePath("/", "layout");
  redirect("/reports");
}
