import type { Metadata } from "next";
import { getFormatter, getTranslations } from "next-intl/server";

import { createSource } from "@/actions/knowledge";
import { ActionForm, type Field } from "@/components/action-form";
import { Card, PageHeader, Section } from "@/components/card";
import { ErrorState } from "@/components/states";
import { BackLink } from "@/components/ui";
import { api } from "@/lib/api";
import { KINDS, LANGUAGES } from "@/lib/knowledge";
import type { KnowledgeSource } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("knowledge"))("sourcesTitle") };
}

export default async function SourcesPage() {
  const [t, format, sources] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<KnowledgeSource[]>("/knowledge/sources"),
  ]);
  if (!sources.ok) return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  const fields: Field[] = [
    { name: "name", label: t("knowledge.sourceName"), maxLength: 200 },
    {
      name: "kind",
      label: t("knowledge.sourceKind"),
      type: "select",
      options: KINDS.map((v) => ({ value: v, label: t(`knowledge.kind_${v}`) })),
    },
    {
      name: "language",
      label: t("knowledge.language"),
      type: "select",
      options: LANGUAGES.map((v) => ({ value: v, label: t(`knowledge.lang_${v}`) })),
    },
    { name: "url", label: t("knowledge.sourceUrl"), optional: true, maxLength: 500 },
    { name: "author", label: t("knowledge.sourceAuthor"), optional: true, maxLength: 200 },
    { name: "license", label: t("knowledge.sourceLicense"), optional: true, maxLength: 200 },
    {
      name: "usage_restrictions",
      label: t("knowledge.sourceRestrictions"),
      optional: true,
      maxLength: 500,
    },
    { name: "published_on", label: t("knowledge.sourcePublished"), optional: true, maxLength: 10 },
    { name: "retrieved_on", label: t("knowledge.sourceRetrieved"), optional: true, maxLength: 10 },
  ];
  return (
    <>
      <BackLink href="/knowledge">{t("knowledge.back")}</BackLink>
      <PageHeader title={t("knowledge.sourcesTitle")} description={t("knowledge.sourcesIntro")} />
      <Card className="max-w-3xl">
        {sources.data.length === 0 ? (
          <p className="text-muted">{t("knowledge.sourceNoneListed")}</p>
        ) : (
          <ul className="flex flex-col gap-4">
            {sources.data.map((s) => (
              <li key={s.id}>
                <span className="block font-medium break-words">{s.name}</span>
                <span className="block text-sm break-words text-muted">
                  {[
                    t(`knowledge.kind_${s.kind}`),
                    s.author,
                    s.license,
                    s.url,
                    s.retrieved_on ?? s.published_on,
                    format.dateTime(new Date(s.created_at), "date"),
                  ]
                    .filter(Boolean)
                    .join(", ")}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <Section title={t("knowledge.newSource")}>
        <Card className="max-w-2xl">
          <ActionForm action={createSource} fields={fields} submitLabel={t("knowledge.sourceSave")} />
        </Card>
      </Section>
    </>
  );
}
