import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { buttonClass } from "@/components/button";
import { EmptyState } from "@/components/states";

export default async function NotFound() {
  const t = await getTranslations();
  return (
    <EmptyState
      icon="alert"
      title={t("notFound.title")}
      body={t("notFound.body")}
      action={
        <Link href="/dashboard" className={buttonClass("secondary")}>
          {t("workspace.back")}
        </Link>
      }
    />
  );
}
