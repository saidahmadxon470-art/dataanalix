"use server";

import { revalidatePath } from "next/cache";

import { saveLocale } from "@/lib/i18n/server";

export async function setLanguage(form: FormData) {
  await saveLocale(form.get("locale"));
  revalidatePath("/", "layout");
}
