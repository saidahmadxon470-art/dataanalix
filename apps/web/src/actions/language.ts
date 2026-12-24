"use server";

import { revalidatePath } from "next/cache";

import { isLocale } from "@/i18n/config";
import { rememberLocale } from "@/i18n/preference";
import { api } from "@/lib/api";
import { getUser } from "@/lib/auth/session";

export async function setLanguage(form: FormData) {
  const locale = form.get("locale");
  if (!isLocale(locale)) return;
  // The profile is what counts for a signed-in user, so it is saved first.
  if (await getUser()) await api("/me", { method: "PATCH", body: { locale } });
  await rememberLocale(locale);
  revalidatePath("/", "layout");
}
