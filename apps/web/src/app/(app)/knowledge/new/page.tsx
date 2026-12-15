import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { createEntry } from "@/actions/knowledge";
import { Card, PageHeader } from "@/components/card";
import { ErrorState } from "@/components/states";
import { KnowledgeForm } from "@/components/knowledge-form";
import { api } from "@/lib/api";
import type { KnowledgeSource } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("knowledge"))("createTitle") };
}

export default async function NewKnowledgePage() {
  const [t, sources] = await Promise.all([
    getTranslations(),
    api<KnowledgeSource[]>("/knowledge/sources"),
  ]);
  if (!sources.ok) return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  return (
    <>
      <Link href="/knowledge" className="text-sm text-brand-700 underline">
        {t("knowledge.back")}
      </Link>
      <PageHeader title={t("knowledge.createTitle")} description={t("knowledge.createIntro")} />
      <Card className="max-w-2xl">
        <KnowledgeForm
          action={createEntry}
          sources={sources.data}
          identity
          submitLabel={t("knowledge.save")}
        />
      </Card>
      <p className="text-sm text-muted">
        <Link href="/knowledge/sources" className="text-brand-700 underline">
          {t("knowledge.newSource")}
        </Link>
      </p>
    </>
  );
}
