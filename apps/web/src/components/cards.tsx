import Link from "next/link";

import type { Dictionary, Locale } from "@/lib/i18n/dictionaries";
import { formatBytes, formatDate } from "@/lib/format";
import type { AnalysisRun, Dataset, Project } from "@dataanalix/shared-types";

import { Badge, type Tone } from "./badge";
import { Card } from "./card";
import { Icon, type IconName } from "./icons";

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
  const body = (
    <Card className={`flex h-full flex-col gap-2 ${muted ? "border-dashed" : ""}`}>
      <span className="flex items-center justify-between gap-2 text-sm text-muted">
        {label}
        <Icon name={icon} className="size-4" />
      </span>
      <span className={muted ? "text-sm font-medium text-muted" : "text-3xl font-semibold"}>
        {value}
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

export function ProjectCard({
  project,
  t,
  locale,
}: {
  project: Project;
  t: Dictionary;
  locale: Locale;
}) {
  return (
    <Link href={`/projects/${project.id}`} className={linkCard}>
      <span className="flex items-center gap-2">
        <Icon name="projects" className="size-4 text-brand-600" />
        <span className="truncate font-semibold">{project.name}</span>
      </span>
      {project.description && (
        <span className="line-clamp-2 text-sm text-muted">{project.description}</span>
      )}
      <span className="mt-auto text-xs text-muted">
        {t.projects.updated}: {formatDate(project.updated_at, locale)}
      </span>
    </Link>
  );
}

const DATASET_TONE: Record<Dataset["status"], Tone> = {
  pending: "wait",
  ready: "good",
  failed: "bad",
};

export function DatasetCard({
  dataset,
  project,
  t,
  locale,
}: {
  dataset: Dataset;
  project?: string;
  t: Dictionary;
  locale: Locale;
}) {
  const facts = [
    project,
    dataset.row_count !== null && `${dataset.row_count} ${t.datasets.rows}`,
    dataset.column_count !== null && `${dataset.column_count} ${t.datasets.columns}`,
    dataset.size_bytes !== null && formatBytes(dataset.size_bytes),
    formatDate(dataset.created_at, locale),
  ].filter(Boolean);
  return (
    <Link href={`/analyst?dataset=${dataset.id}`} className={linkCard}>
      <span className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex min-w-0 items-center gap-2">
          <Icon name="datasets" className="size-4 text-brand-600" />
          <span className="truncate font-semibold">{dataset.name}</span>
        </span>
        <Badge tone={DATASET_TONE[dataset.status]}>{t.datasets.status[dataset.status]}</Badge>
      </span>
      <span className="mt-auto text-xs text-muted">{facts.join(" · ")}</span>
    </Link>
  );
}

const RUN_TONE: Record<AnalysisRun["status"], Tone> = {
  queued: "neutral",
  running: "wait",
  succeeded: "good",
  failed: "bad",
};

export function AnalysisList({
  runs,
  datasets,
  t,
  locale,
}: {
  runs: AnalysisRun[];
  datasets: Map<string, string>;
  t: Dictionary;
  locale: Locale;
}) {
  return (
    <Card className="!p-0">
      <ul className="divide-y divide-line">
        {runs.map((run) => (
          <li key={run.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3">
            <Icon name="chart" className="size-4 text-brand-600" />
            <span className="min-w-0 flex-1">
              <span className="block truncate font-medium">{run.operation}</span>
              <span className="block truncate text-xs text-muted">
                {[datasets.get(run.dataset_id), formatDate(run.created_at, locale)]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            </span>
            <Badge tone={RUN_TONE[run.status]}>{t.history.status[run.status]}</Badge>
          </li>
        ))}
      </ul>
    </Card>
  );
}
