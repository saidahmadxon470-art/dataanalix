import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { buttonClass } from "@/components/button";
import { EmptyState } from "@/components/states";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("notFound"))("title") };
}

/** Addresses that match no page; without this Next.js shows its own English text. */
export default async function NotFound() {
  const t = await getTranslations("notFound");
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center p-6">
      <EmptyState
        icon="alert"
        title={t("title")}
        body={t("body")}
        action={
          <Link href="/" className={buttonClass("secondary")}>
            {t("home")}
          </Link>
        }
      />
    </main>
  );
}
