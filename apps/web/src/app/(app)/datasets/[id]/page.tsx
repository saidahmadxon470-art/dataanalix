import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getFormatter, getLocale, getTranslations } from "next-intl/server";
import { Suspense } from "react";

import { deleteDataset, renameDataset } from "@/actions/datasets";
import { ActionForm } from "@/components/action-form";
import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, PageHeader } from "@/components/card";
import { DATASET_TONE } from "@/components/cards";
import { DataProfile } from "@/components/data-profile";
import { DataViewer } from "@/components/data-viewer";
import { DatasetVersions } from "@/components/dataset-versions";
import { DeskSkeleton } from "@/components/desk/desk";
import { FirstDesk } from "@/components/desk/first-desk";
import { Icon } from "@/components/icons";
import { Menu, type MenuItem } from "@/components/menu";
import { Row, Rows } from "@/components/rows";
import { ErrorState } from "@/components/states";
import { PageTabs } from "@/components/tabs";
import { BackLink, TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getAIStatus } from "@/lib/data";
import { queryOf } from "@/lib/desk";
import { fileSize, isUuid } from "@/lib/format";
import { choice, one } from "@/lib/list-query";
import type { AnalysisRun, Dataset, DatasetImpact, Page, Project } from "@dataanalix/shared-types";

const TABS = ["charts", "table", "columns", "about"] as const;
const GOES = ["versions", "charts", "analyses", "conversations", "reports"] as const;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("datasets"))("title") };
}

/** One file: its charts first, then the rows, how clean they are, and where they came from. */
export default async function DatasetPage({
  params,
  searchParams,
}: PageProps<"/datasets/[id]">) {
  await requireUser();
  const [{ id }, raw] = await Promise.all([params, searchParams]);
  if (!isUuid(id)) notFound();
  const [t, result, impact, ai] = await Promise.all([
    getTranslations(),
    api<Dataset>(`/datasets/${id}`),
    api<DatasetImpact>(`/datasets/${id}/impact`),
    getAIStatus(),
  ]);
  if (!result.ok) {
    // Someone else's dataset looks exactly like one that does not exist.
    if (result.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const dataset = result.data;
  const hasFile = dataset.status === "ready" && dataset.uploaded_at !== null;
  const tab = hasFile ? choice(raw, "tab", TABS) : "about";

  // What is deleted together with the file: only what there is.
  const goes = GOES.flatMap((what) => {
    const count = impact.ok ? impact.data[what] : 0;
    return count > 0 ? [t(`datasets.goes.${what}`, { count })] : [];
  });
  const items: MenuItem[] = [
    ...(hasFile
      ? ([
          { label: t("datasets.ownChart"), icon: "chart", href: `/datasets/${id}/charts/new` },
          { label: t("datasets.clean"), icon: "broom", href: `/datasets/${id}/clean` },
          { label: t("datasets.combineWith"), icon: "copy", href: `/datasets/combine?file=${id}` },
          {
            label: t(dataset.parent_id ? "datasets.downloadCleaned" : "datasets.download"),
            icon: "download",
            href: `/api/datasets/${id}/file`,
            download: true,
          },
        ] satisfies MenuItem[])
      : []),
    {
      label: t("datasets.rename"),
      icon: "pencil",
      dialog: {
        title: t("datasets.renameTitle"),
        body: (
          <ActionForm
            action={renameDataset}
            hidden={{ datasetId: id }}
            submitLabel={t("datasets.save")}
            fields={[
              {
                name: "datasetName",
                label: t("fields.datasetName"),
                maxLength: 120,
                defaultValue: dataset.name,
              },
            ]}
          />
        ),
      },
    },
    {
      label: t("datasets.delete"),
      icon: "trash",
      danger: true,
      dialog: {
        title: t("datasets.deleteTitle"),
        body: (
          <>
            <p className="mb-4 flex flex-col gap-2 text-sm break-words text-muted">
              {t("datasets.deleteBody", { name: dataset.name })}
              {goes.length > 0 && (
                <strong className="text-red-700">
                  {t("datasets.deleteImpact", { list: goes.join(", ") })}
                </strong>
              )}
            </p>
            <ActionForm
              action={deleteDataset}
              hidden={{ datasetId: id }}
              submitLabel={t("datasets.deleteConfirm")}
              variant="danger"
            />
          </>
        ),
      },
    },
  ];

  return (
    <>
      <BackLink href="/datasets">{t("datasets.title")}</BackLink>
      <PageHeader
        title={dataset.name}
        actions={
          <>
            {hasFile && (
              <Link href={`/datasets/${id}/reports/new`} className={buttonClass("primary")}>
                <Icon name="report" className="size-5" />
                {t("desk.report")}
              </Link>
            )}
            {hasFile && ai.ok && ai.data.available && (
              <Link href={`/analyst?dataset=${id}`} className={buttonClass("secondary")}>
                <Icon name="analyst" className="size-5" />
                {t("datasets.ask")}
              </Link>
            )}
          </>
        }
        menu={<Menu label={t("datasets.more")} closeLabel={t("common.close")} items={items} />}
      />
      {one(raw, "download") === "failed" && (
        <ErrorState message={t("datasets.downloadFailed")} />
      )}
      {hasFile && (
        <PageTabs
          label={t("datasets.tabs.label")}
          tabs={TABS.map((name) => ({
            href: name === "charts" ? `/datasets/${id}` : `/datasets/${id}?tab=${name}`,
            label: t(`datasets.tabs.${name}`),
            current: name === tab,
          }))}
        />
      )}

      {tab === "charts" && (
        <>
          <Suspense fallback={<DeskSkeleton note={t("desk.loading")} />}>
            <FirstDesk dataset={dataset} query={queryOf((name) => one(raw, name))} mode="full" />
          </Suspense>
          {dataset.charts > 0 && (
            <Rows>
              <Row
                href={`/charts?dataset_id=${id}`}
                icon="chart"
                title={t("datasets.savedCharts")}
                note={t("projects.chartCount", { count: dataset.charts })}
              />
            </Rows>
          )}
        </>
      )}
      {tab === "table" && <DataViewer datasetId={id} counted={dataset.row_count !== null} />}
      {tab === "columns" && <DataProfile datasetId={id} sizeBytes={dataset.size_bytes} />}
      {tab === "about" && <About dataset={dataset} hasFile={hasFile} />}
    </>
  );
}

async function About({ dataset, hasFile }: { dataset: Dataset; hasFile: boolean }) {
  const [t, format, locale, project, versions, runs, parent] = await Promise.all([
    getTranslations(),
    getFormatter(),
    getLocale(),
    api<Project>(`/projects/${dataset.project_id}`),
    api<Dataset[]>(`/datasets/${dataset.id}/versions`),
    api<Page<AnalysisRun>>(`/datasets/${dataset.id}/analysis-runs?limit=20`),
    dataset.parent_id ? api<Dataset>(`/datasets/${dataset.parent_id}`) : null,
  ]);
  const date = (value: string | null) => value && format.dateTime(new Date(value), "date");
  const count = (value: number | null) =>
    value === null ? t("datasets.notProfiled") : format.number(value);
  const facts: [string, string | null][] = [
    [t("datasets.fileName"), dataset.original_filename],
    [t("datasets.rowCount"), hasFile ? count(dataset.row_count) : null],
    [t("datasets.columnCount"), hasFile ? count(dataset.column_count) : null],
    [t("datasets.format"), hasFile ? dataset.source_format.toUpperCase() : null],
    [
      t("datasets.size"),
      dataset.size_bytes === null ? null : fileSize(format, dataset.size_bytes, locale),
    ],
    [t("datasets.uploaded"), date(dataset.uploaded_at)],
    [t("datasets.added"), hasFile ? null : date(dataset.created_at)],
  ];
  return (
    <>
      <Card className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={DATASET_TONE[dataset.status]}>
            {t(`datasets.status.${dataset.status}`)}
          </Badge>
          <Badge tone={dataset.parent_id || dataset.combined_from ? "brand" : "neutral"}>
            {t(
              dataset.parent_id
                ? "datasets.cleaned"
                : dataset.combined_from
                  ? "datasets.combined"
                  : "datasets.original",
            )}
          </Badge>
          {dataset.combined_from && (
            <span className="text-sm text-muted">
              {t("datasets.combinedFrom")}{" "}
              {dataset.combined_from.map((file, n) => (
                <span key={file.id}>
                  {n > 0 && ", "}
                  <TextLink href={`/datasets/${file.id}`}>{file.name}</TextLink>
                </span>
              ))}
            </span>
          )}
          {parent?.ok && (
            <span className="text-sm text-muted">
              {t("cleaning.madeFrom")}{" "}
              <TextLink href={`/datasets/${parent.data.id}`}>{parent.data.name}</TextLink>
            </span>
          )}
          {dataset.parent_id && !parent?.ok && (
            <span className="text-sm text-muted">{t("datasets.sourceMissing")}</span>
          )}
        </div>
        {!hasFile && <p className="text-muted">{t("datasets.noFile")}</p>}
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {facts.map(([label, value]) =>
            value ? (
              <div key={label} className="min-w-0">
                <dt className="text-sm text-muted">{label}</dt>
                <dd className="font-medium break-words">{value}</dd>
              </div>
            ) : null,
          )}
          {project.ok && (
            <div className="min-w-0">
              <dt className="text-sm text-muted">{t("datasets.project")}</dt>
              <dd className="break-words">
                <TextLink href={`/projects/${project.data.id}`}>{project.data.name}</TextLink>
              </dd>
            </div>
          )}
        </dl>
      </Card>
      <DatasetVersions
        versions={versions.ok ? versions.data : []}
        runs={runs.ok ? runs.data.items : []}
      />
    </>
  );
}
