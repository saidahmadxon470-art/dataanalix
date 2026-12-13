import { getDictionary } from "@/lib/i18n/server";

// Shown while a page is prepared. It contains no user data.
export default async function Loading() {
  const t = await getDictionary();
  return <p role="status">{t.loading}</p>;
}
