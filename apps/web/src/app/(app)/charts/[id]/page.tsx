import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { deleteChart } from "@/actions/charts";
import { ActionForm } from "@/components/action-form";
import { PageHeader } from "@/components/card";
import { ChartBuilder } from "@/components/chart-builder";
import { Dialog } from "@/components/dialog";
import { ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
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
      <TextLink href="/charts">← {t("charts.title")}</TextLink>
      <PageHeader
        title={chart.name}
        description={dataset.ok ? dataset.data.name : undefined}
        actions={
          <Dialog
            label={t("charts.delete")}
            title={t("charts.deleteTitle")}
            closeLabel={t("common.close")}
            variant="secondary"
          >
            <p className="mb-4 text-sm break-words text-muted">
              {t("charts.deleteBody", { name: chart.name })}
            </p>
            <ActionForm
              action={deleteChart}
              hidden={{ chartId: chart.id }}
              submitLabel={t("charts.deleteConfirm")}
              variant="danger"
            />
          </Dialog>
        }
      />
      {/* A copy saved from here is another chart: the builder starts over for it. */}
      <ChartBuilder key={chart.id} datasetId={chart.dataset_id} chart={chart} />
    </>
  );
}
