import Link from "next/link";
import { useFormatter, useTranslations } from "next-intl";

import { fileSize } from "@/lib/format";
import type {
  ActivityItem,
  AnalysisRunListItem,
  Dataset,
  Project,
} from "@dataanalix/shared-types";

import { Badge, type Tone } from "./badge";
import { Card } from "./card";
import { Icon, type IconName } from "./icons";
import type en from "../../messages/en.json";

export function StatCard({
  label,
  value,
  icon,
  href,
  muted,
}: {
  label: string;
  value: number | string;
  icon: IconName;
  href?: string;
  muted?: boolean;
}) {
  const format = useFormatter();
  const body = (
    <Card
      className={`flex h-full flex-col gap-2 ${muted ? "border-dashed" : ""}`}
    >
      <span className="flex items-center justify-between gap-2 text-sm text-muted">
        {label}
        <Icon name={icon} className="size-4" />
      </span>
      <span
        className={
          muted ? "text-sm font-medium text-muted" : "text-3xl font-semibold"
        }
      >
        {typeof value === "number" ? format.number(value) : value}
      </span>
    </Card>
  );
  return href ? (
    <Link href={href} className="rounded-card hover:shadow-sm">
      {body}
    </Link>
  ) : (
    body
  );
}

const linkCard =
  "flex h-full min-w-0 flex-col gap-2 rounded-card border border-line bg-surface p-4 " +
  "transition-colors hover:border-brand-600";

export function ProjectCard({ project }: { project: Project }) {
  const t = useTranslations("projects");
  const format = useFormatter();
  const counts = [
    t("datasetCount", { count: project.datasets }),
    t("chartCount", { count: project.charts }),
    t("analysisCount", { count: project.analyses }),
  ];
  return (
    <Link href={`/projects/${project.id}`} className={linkCard}>
      <span className="flex items-center gap-2">
        <Icon name="projects" className="size-4 text-brand-600" />
        <span className="truncate font-semibold">{project.name}</span>
      </span>
      {project.description && (
        <span className="line-clamp-2 text-sm text-muted">
          {project.description}
        </span>
      )}
      <span className="mt-auto flex flex-col gap-0.5 text-xs text-muted">
        <span>{counts.join(" · ")}</span>
        <span>
          {t("lastActivity", {
            date: format.dateTime(new Date(project.last_activity_at), "date"),
          })}
        </span>
      </span>
    </Link>
  );
}

export const DATASET_TONE: Record<Dataset["status"], Tone> = {
  pending: "wait",
  uploading: "wait",
  ready: "good",
  failed: "bad",
};

export function DatasetCard({
  dataset,
  project,
}: {
  dataset: Dataset;
  project?: string;
}) {
  const t = useTranslations("datasets");
  const format = useFormatter();
  const facts = [
    project,
    dataset.parent_name && t("madeFrom", { name: dataset.parent_name }),
    dataset.row_count !== null && t("rows", { count: dataset.row_count }),
    dataset.column_count !== null &&
      t("columns", { count: dataset.column_count }),
    dataset.original_filename &&
      dataset.uploaded_at &&
      dataset.source_format.toUpperCase(),
    dataset.size_bytes !== null && fileSize(format, dataset.size_bytes),
    format.dateTime(new Date(dataset.created_at), "date"),
  ].filter(Boolean);
  return (
    <Link href={`/datasets/${dataset.id}`} className={linkCard}>
      <span className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex min-w-0 items-center gap-2">
          <Icon name="datasets" className="size-4 text-brand-600" />
          <span className="truncate font-semibold">{dataset.name}</span>
        </span>
        <span className="flex gap-1">
          <Badge tone={dataset.parent_id ? "brand" : "neutral"}>
            {t(dataset.parent_id ? "cleaned" : "original")}
          </Badge>
          <Badge tone={DATASET_TONE[dataset.status]}>
            {t(`status.${dataset.status}`)}
          </Badge>
        </span>
      </span>
      <span className="mt-auto text-xs text-muted">{facts.join(" · ")}</span>
    </Link>
  );
}

const RUN_TONE: Record<AnalysisRunListItem["status"], Tone> = {
  queued: "neutral",
  running: "wait",
  succeeded: "good",
  failed: "bad",
};

/** The label of an operation; a name this version does not know is shown as it is. */
export function useOperationLabel() {
  const t = useTranslations("history");
  return (operation: string) => {
    if (operation === "clean") return t("cleaning");
    const key =
      `operations.${operation}` as `operations.${keyof typeof en.history.operations}`;
    return t.has(key) ? t(key) : operation;
  };
}

export function AnalysisList({ runs }: { runs: AnalysisRunListItem[] }) {
  const t = useTranslations("history");
  const format = useFormatter();
  const label = useOperationLabel();
  return (
    <Card className="!p-0">
      <ul className="divide-y divide-line">
        {runs.map((run) => (
          <li
            key={run.id}
            className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3"
          >
            <Icon name="chart" className="size-4 text-brand-600" />
            <span className="min-w-0 flex-1">
              <Link
                href={`/history/${run.id}`}
                className="block truncate font-medium hover:underline"
              >
                {label(run.operation)}
              </Link>
              <span className="block truncate text-xs text-muted">
                {[
                  run.dataset_name,
                  run.project_name,
                  run.status === "succeeded" && run.rows_used !== null
                    ? t("rowsUsed", { count: run.rows_used })
                    : null,
                  format.dateTime(new Date(run.created_at), "date"),
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            </span>
            <Badge tone={RUN_TONE[run.status]}>
              {t(`status.${run.status}`)}
            </Badge>
          </li>
        ))}
      </ul>
    </Card>
  );
}

const ACTIVITY_LINK = {
  project: (item: ActivityItem) => `/projects/${item.id}`,
  upload: (item: ActivityItem) => `/datasets/${item.id}`,
  cleaning: (item: ActivityItem) =>
    item.dataset_id && item.status === "failed"
      ? `/datasets/${item.dataset_id}`
      : `/datasets/${item.id}`,
  analysis: (item: ActivityItem) => `/history/${item.id}`,
  chart: (item: ActivityItem) => `/charts/${item.id}`,
};

/** What happened lately. Every line opens the record it is about. */
export function ActivityFeed({ items }: { items: ActivityItem[] }) {
  const t = useTranslations("workspace");
  const format = useFormatter();
  const label = useOperationLabel();
  return (
    <Card className="!p-0">
      <ul className="divide-y divide-line">
        {items.map((item) => (
          <li
            key={`${item.kind}-${item.id}-${item.at}`}
            className="flex items-center gap-3 px-4 py-3"
          >
            <Icon
              name={
                item.kind === "chart"
                  ? "chart"
                  : item.kind === "project"
                    ? "projects"
                    : "datasets"
              }
              className="size-4 shrink-0 text-brand-600"
            />
            <span className="min-w-0 flex-1">
              <Link
                href={ACTIVITY_LINK[item.kind](item)}
                className="block truncate text-sm font-medium hover:underline"
              >
                {item.kind === "analysis" ? label(item.title) : item.title}
              </Link>
              <span className="block truncate text-xs text-muted">
                {[
                  t(`kind.${item.kind}`),
                  item.kind !== "project" && item.kind !== "upload"
                    ? item.dataset_name
                    : null,
                  item.project_name,
                  format.dateTime(new Date(item.at), "date"),
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            </span>
            {item.status === "failed" && (
              <Badge tone="bad">{t("activityFailed")}</Badge>
            )}
            {item.status === "unfinished" && (
              <Badge tone="wait">{t("activityUnfinished")}</Badge>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}
