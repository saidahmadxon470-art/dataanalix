import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getLocale, getTranslations } from "next-intl/server";

import { PageHeader } from "@/components/card";
import { ReportForm } from "@/components/report-form";
import { ErrorState } from "@/components/states";
import { BackLink } from "@/components/ui";
import { DEFAULT_LOCALE, isLocale } from "@/i18n/config";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isDay } from "@/lib/desk";
import { isUuid } from "@/lib/format";
import type { Dataset, SalesColumnsGuess } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("reports"))("new") };
}

export default async function NewReportPage({
  params,
  searchParams,
}: PageProps<"/datasets/[id]/reports/new">) {
  await requireUser();
  const [{ id }, { sheet, from, to }] = await Promise.all([params, searchParams]);
  if (!isUuid(id)) notFound();
  const asked = typeof sheet === "string" && /^\d{1,2}$/.test(sheet) ? `?sheet=${sheet}` : "";
  const [t, locale, dataset, guess] = await Promise.all([
    getTranslations(),
    getLocale(),
    api<Dataset>(`/datasets/${id}`),
    // Reads the file.
    api<SalesColumnsGuess>(`/datasets/${id}/report-columns${asked}`, { timeout: 60_000 }),
  ]);
  if (!dataset.ok) {
    if (dataset.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  if (dataset.data.status !== "ready" || dataset.data.uploaded_at === null) notFound();
  if (!guess.ok) return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;

  return (
    <>
      <BackLink href={`/datasets/${dataset.data.id}`}>{dataset.data.name}</BackLink>
      <PageHeader title={t("reports.newFor")} description={t("reports.newIntro")} />
      {guess.data.status === "preparing" ? (
        <ErrorState message={t("reports.preparing")} retry={t("common.retry")} />
      ) : (
        <ReportForm
          datasetId={dataset.data.id}
          guess={guess.data}
          asked={isDay(from) && isDay(to) && from <= to ? { first: from, last: to } : {}}
          sheetChosen={asked !== ""}
          defaultLanguage={isLocale(locale) ? locale : DEFAULT_LOCALE}
        />
      )}
    </>
  );
}
