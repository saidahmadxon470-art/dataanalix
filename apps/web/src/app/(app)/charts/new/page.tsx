import type { Metadata } from "next";
import Link from "next/link";
import { getFormatter, getTranslations } from "next-intl/server";

import { buttonClass } from "@/components/button";
import { PageHeader } from "@/components/card";
import { Row, Rows } from "@/components/rows";
import { EmptyState, ErrorState } from "@/components/states";
import { BackLink } from "@/components/ui";
import { requireUser } from "@/lib/auth/session";
import { getDatasets } from "@/lib/data";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("charts"))("new") };
}

export default async function NewChartPage() {
  await requireUser();
  const [t, format, result] = await Promise.all([
    getTranslations(),
    getFormatter(),
    getDatasets(),
  ]);
  if (!result.ok) {
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const datasets = result.data.items.filter((d) => d.status === "ready" && d.uploaded_at !== null);

  return (
    <>
      <BackLink href="/charts">{t("charts.title")}</BackLink>
      <PageHeader title={t("charts.new")} description={t("charts.chooseDataset")} />
      {datasets.length === 0 ? (
        <EmptyState
          icon="datasets"
          title={t("charts.noFilesTitle")}
          body={t("charts.noFiles")}
          action={
            <Link href="/datasets" className={buttonClass("primary")}>
              {t("nav.files")}
            </Link>
          }
        />
      ) : (
        <Rows label={t("charts.chooseDataset")}>
          {datasets.map((dataset) => (
            <Row
              key={dataset.id}
              href={`/datasets/${dataset.id}/charts/new`}
              icon="table"
              title={dataset.name}
              note={format.dateTime(new Date(dataset.created_at), "date")}
            />
          ))}
        </Rows>
      )}
    </>
  );
}
