import { getTranslations } from "next-intl/server";

import { Skeleton } from "@/components/states";

// Shown while a page is prepared. It contains no user data.
export default async function Loading() {
  const t = await getTranslations();
  return (
    <div role="status" className="flex flex-col gap-6">
      <span className="sr-only">{t("loading")}</span>
      <Skeleton className="h-8 w-56" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-24" />
        ))}
      </div>
      <Skeleton className="h-48" />
    </div>
  );
}
