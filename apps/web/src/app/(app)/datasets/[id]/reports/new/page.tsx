import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getLocale, getTranslations } from "next-intl/server";

import { PageHeader } from "@/components/card";
import { ReportForm } from "@/components/report-form";
import { ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type { Dataset, SalesColumnsGuess } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("reports"))("new") };
}

export default async function NewReportPage({ params }: PageProps<"/datasets/[id]/reports/new">) {
  await requireUser();
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const [t, locale, dataset, guess] = await Promise.all([
    getTranslations(),
    getLocale(),
    api<Dataset>(`/datasets/${id}`),
    api<SalesColumnsGuess>(`/datasets/${id}/report-columns`),
  ]);
  if (!dataset.ok) {
    if (dataset.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  if (dataset.data.status !== "ready" || dataset.data.uploaded_at === null) notFound();
  if (!guess.ok) return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;

  return (
    <>
      <TextLink href={`/datasets/${dataset.data.id}`}>← {dataset.data.name}</TextLink>
      <PageHeader
        title={t("reports.newFor", { name: dataset.data.name })}
        description={t("reports.newIntro")}
      />
      {guess.data.status === "preparing" ? (
        <ErrorState message={t("reports.preparing")} retry={t("common.retry")} />
      ) : (
        <ReportForm
          datasetId={dataset.data.id}
          guess={guess.data}
          defaultLanguage={locale === "uz" ? "uz" : "en"}
        />
      )}
    </>
  );
}
