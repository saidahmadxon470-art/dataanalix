import Link from "next/link";

import { buttonClass } from "@/components/button";
import { EmptyState } from "@/components/states";
import { getDictionary } from "@/lib/i18n/server";

export default async function NotFound() {
  const t = await getDictionary();
  return (
    <EmptyState
      icon="alert"
      title="404"
      body={t.common.notFound}
      action={
        <Link href="/dashboard" className={buttonClass("secondary")}>
          {t.workspace.back}
        </Link>
      }
    />
  );
}
