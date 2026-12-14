import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getFormatter, getTranslations } from "next-intl/server";

import { deleteDataset } from "@/actions/datasets";
import { ActionForm } from "@/components/action-form";
import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, PageHeader } from "@/components/card";
import { DATASET_TONE } from "@/components/cards";
import { DataProfile } from "@/components/data-profile";
import { DataViewer } from "@/components/data-viewer";
import { DatasetVersions } from "@/components/dataset-versions";
import { Dialog } from "@/components/dialog";
import { ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { fileSize, isUuid } from "@/lib/format";
import type { AnalysisRun, Dataset, Page, Project } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("datasets"))("details") };
}

export default async function DatasetPage({
  params,
  searchParams,
}: PageProps<"/datasets/[id]">) {
  await requireUser();
  const [{ id }, query] = await Promise.all([params, searchParams]);
  if (!isUuid(id)) notFound();
  const [t, format, result] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<Dataset>(`/datasets/${id}`),
  ]);
  if (!result.ok) {
    // Someone else's dataset looks exactly like one that does not exist.
    if (result.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const dataset = result.data;
  const [project, versions, runs, parent] = await Promise.all([
    api<Project>(`/projects/${dataset.project_id}`),
    api<Dataset[]>(`/datasets/${id}/versions`),
    api<Page<AnalysisRun>>(`/datasets/${id}/analysis-runs?limit=20`),
    dataset.parent_id ? api<Dataset>(`/datasets/${dataset.parent_id}`) : null,
  ]);
  const hasFile = dataset.status === "ready" && dataset.uploaded_at !== null;

  const date = (value: string | null) => value && format.dateTime(new Date(value), "date");
  const count = (value: number | null) =>
    value === null ? t("datasets.notProfiled") : format.number(value);
  const facts: [string, string | null][] = [
    [t("datasets.fileName"), dataset.original_filename],
    [t("datasets.format"), hasFile ? dataset.source_format.toUpperCase() : null],
    [t("datasets.size"), dataset.size_bytes === null ? null : fileSize(format, dataset.size_bytes)],
    [t("datasets.uploaded"), date(dataset.uploaded_at)],
    [t("datasets.added"), date(dataset.created_at)],
    [t("datasets.rowCount"), count(dataset.row_count)],
    [t("datasets.columnCount"), count(dataset.column_count)],
  ];

  return (
    <>
      <TextLink href="/datasets">← {t("datasets.title")}</TextLink>
      <PageHeader
        title={dataset.name}
        description={dataset.description ?? undefined}
        actions={
          <>
            {hasFile && (
              <Link
                href={`/datasets/${dataset.id}/charts/new`}
                className={buttonClass("primary")}
              >
                {t("charts.new")}
              </Link>
            )}
            {hasFile && (
              <Link href={`/datasets/${dataset.id}/clean`} className={buttonClass("secondary")}>
                {t("cleaning.open")}
              </Link>
            )}
            {hasFile && (
              <a href={`/api/datasets/${dataset.id}/file`} download className={buttonClass("secondary")}>
                {t(dataset.parent_id ? "datasets.downloadCleaned" : "datasets.download")}
              </a>
            )}
            <Dialog
              label={t("datasets.delete")}
              title={t("datasets.deleteTitle")}
              closeLabel={t("common.close")}
              variant="secondary"
            >
              <p className="mb-4 text-sm break-words text-muted">
                {t("datasets.deleteBody", { name: dataset.name })}
                {versions.ok && versions.data.length > 0 && (
                  <strong className="mt-2 block text-red-700">
                    {t("cleaning.deleteVersions", { count: versions.data.length })}
                  </strong>
                )}
              </p>
              <ActionForm
                action={deleteDataset}
                hidden={{ datasetId: dataset.id }}
                submitLabel={t("datasets.deleteConfirm")}
                variant="danger"
              />
            </Dialog>
          </>
        }
      />
      {parent?.ok && (
        <p className="text-sm text-muted">
          {t("cleaning.madeFrom")}{" "}
          <TextLink href={`/datasets/${parent.data.id}`}>{parent.data.name}</TextLink>
        </p>
      )}
      {query.download === "failed" && <ErrorState message={t("datasets.downloadFailed")} />}
      {hasFile && <DataViewer datasetId={dataset.id} counted={dataset.row_count !== null} />}
      {hasFile && <DataProfile datasetId={dataset.id} sizeBytes={dataset.size_bytes} />}

      <DatasetVersions
        versions={versions.ok ? versions.data : []}
        runs={runs.ok ? runs.data.items : []}
      />

      <Card className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold">{t("datasets.details")}</h2>
          <Badge tone={DATASET_TONE[dataset.status]}>{t(`datasets.status.${dataset.status}`)}</Badge>
        </div>
        {!hasFile && <p className="text-sm text-muted">{t("datasets.noFile")}</p>}
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {facts.map(([label, value]) =>
            value ? (
              <div key={label} className="min-w-0">
                <dt className="text-xs text-muted">{label}</dt>
                <dd className="font-medium break-words">{value}</dd>
              </div>
            ) : null,
          )}
          {project.ok && (
            <div className="min-w-0">
              <dt className="text-xs text-muted">{t("datasets.project")}</dt>
              <dd className="break-words">
                <TextLink href={`/projects/${project.data.id}`}>{project.data.name}</TextLink>
              </dd>
            </div>
          )}
        </dl>
      </Card>
    </>
  );
}
