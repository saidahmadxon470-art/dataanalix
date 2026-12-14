import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { buttonClass } from "@/components/button";
import { Card, PageHeader } from "@/components/card";
import { Icon } from "@/components/icons";
import { EmptyState, ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { requireUser } from "@/lib/auth/session";
import { getDatasets } from "@/lib/data";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("charts"))("new") };
}

export default async function NewChartPage() {
  await requireUser();
  const [t, result] = await Promise.all([getTranslations(), getDatasets()]);
  if (!result.ok) {
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const datasets = result.data.items.filter((d) => d.status === "ready" && d.uploaded_at !== null);

  return (
    <>
      <TextLink href="/charts">← {t("charts.title")}</TextLink>
      <PageHeader title={t("charts.new")} description={t("charts.chooseDataset")} />
      {datasets.length === 0 ? (
        <EmptyState
          icon="datasets"
          title={t("charts.noFilesTitle")}
          body={t("charts.noFiles")}
          action={
            <Link href="/datasets" className={buttonClass("primary")}>
              {t("nav.datasets")}
            </Link>
          }
        />
      ) : (
        <Card className="!p-0">
          <ul className="divide-y divide-line">
            {datasets.map((dataset) => (
              <li key={dataset.id}>
                <Link
                  href={`/datasets/${dataset.id}/charts/new`}
                  className="flex items-center gap-3 px-4 py-3 font-medium hover:bg-canvas"
                >
                  <Icon name="table" className="size-4 text-brand-600" />
                  <span className="min-w-0 flex-1 truncate">{dataset.name}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
