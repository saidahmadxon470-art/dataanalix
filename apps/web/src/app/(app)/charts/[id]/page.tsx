import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { deleteChart } from "@/actions/charts";
import { ActionForm } from "@/components/action-form";
import { PageHeader } from "@/components/card";
import { ChartBuilder } from "@/components/chart-builder";
import { Menu } from "@/components/menu";
import { ErrorState } from "@/components/states";
import { BackLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type { Chart, Dataset } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("charts"))("title") };
}

export default async function ChartPage({ params }: PageProps<"/charts/[id]">) {
  await requireUser();
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const [t, result] = await Promise.all([getTranslations(), api<Chart>(`/charts/${id}`)]);
  if (!result.ok) {
    // Someone else's chart looks exactly like one that does not exist.
    if (result.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const chart = result.data;
  const dataset = await api<Dataset>(`/datasets/${chart.dataset_id}`);

  return (
    <>
      <BackLink href="/charts">{t("charts.title")}</BackLink>
      <PageHeader
        title={chart.name}
        description={dataset.ok ? dataset.data.name : undefined}
        actions={
          <Menu
            label={t("datasets.more")}
            closeLabel={t("common.close")}
            items={[
              ...(dataset.ok
                ? [
                    {
                      label: dataset.data.name,
                      icon: "table" as const,
                      href: `/datasets/${chart.dataset_id}`,
                    },
                  ]
                : []),
              {
                label: t("charts.delete"),
                icon: "trash",
                danger: true,
                dialog: {
                  title: t("charts.deleteTitle"),
                  body: (
                    <>
                      <p className="mb-4 break-words text-muted">
                        {t("charts.deleteBody", { name: chart.name })}
                      </p>
                      <ActionForm
                        action={deleteChart}
                        hidden={{ chartId: chart.id }}
                        submitLabel={t("charts.deleteConfirm")}
                        variant="danger"
                      />
                    </>
                  ),
                },
              },
            ]}
          />
        }
      />
      {/* A copy saved from here is another chart: the builder starts over for it. */}
      <ChartBuilder key={chart.id} datasetId={chart.dataset_id} chart={chart} />
    </>
  );
}
