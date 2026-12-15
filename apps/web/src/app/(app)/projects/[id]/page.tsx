import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getFormatter, getTranslations } from "next-intl/server";

import { PageHeader, Section } from "@/components/card";
import { ActivityFeed, AnalysisList, DatasetCard } from "@/components/cards";
import { Icon } from "@/components/icons";
import { ProjectActions } from "@/components/project-actions";
import { EmptyState, ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { UploadPanel } from "@/components/upload-panel";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type {
  ActivityItem,
  AnalysisRunListItem,
  Chart,
  Dataset,
  Page,
  Project,
} from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("projects"))("title") };
}

export default async function ProjectPage({ params }: PageProps<"/projects/[id]">) {
  await requireUser();
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const [t, format, project, datasets, charts, runs, activity] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<Project>(`/projects/${id}`),
    api<Page<Dataset>>(`/projects/${id}/datasets?limit=100`),
    api<Page<Chart>>(`/charts?project_id=${id}&limit=6`),
    api<Page<AnalysisRunListItem>>(`/analysis-runs?project_id=${id}&limit=5`),
    api<Page<ActivityItem>>(`/activity?project_id=${id}&limit=8`),
  ]);
  if (!project.ok) {
    // Someone else's project looks exactly like one that does not exist.
    if (project.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const failed = <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  const date = (value: string) => format.dateTime(new Date(value), "date");
  const counts = [
    t("projects.datasetCount", { count: project.data.datasets }),
    t("projects.chartCount", { count: project.data.charts }),
    t("projects.analysisCount", { count: project.data.analyses }),
  ].join(" · ");

  return (
    <>
      <TextLink href="/projects">← {t("projects.title")}</TextLink>
      <PageHeader
        title={project.data.name}
        description={project.data.description ?? undefined}
        actions={<ProjectActions project={project.data} />}
      />
      <p className="text-sm text-muted">
        {[
          counts,
          t("projects.created", { date: date(project.data.created_at) }),
          t("projects.lastActivity", { date: date(project.data.last_activity_at) }),
        ].join(" · ")}
      </p>
      <Section title={t("dashboard.upload")}>
        <UploadPanel projects={[project.data]} />
      </Section>
      <Section title={t("projects.datasetsIn")}>
        {!datasets.ok ? (
          failed
        ) : datasets.data.items.length === 0 ? (
          <EmptyState icon="datasets" title={t("datasets.emptyTitle")} body={t("datasets.emptyBody")} />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {datasets.data.items.map((dataset) => (
              <DatasetCard key={dataset.id} dataset={dataset} />
            ))}
          </div>
        )}
      </Section>
      <Section
        title={t("projects.chartsIn")}
        action={
          <TextLink href={`/charts?project_id=${id}`}>{t("common.viewAll")}</TextLink>
        }
      >
        {!charts.ok ? (
          failed
        ) : charts.data.items.length === 0 ? (
          <EmptyState icon="chart" title={t("charts.noneTitle")} body={t("charts.none")} />
        ) : (
          <ul className="grid gap-3 sm:grid-cols-2">
            {charts.data.items.map((chart) => (
              <li key={chart.id}>
                <Link
                  href={`/charts/${chart.id}`}
                  className="flex min-w-0 items-center gap-3 rounded-card border border-line bg-surface p-4 hover:border-brand-600"
                >
                  <Icon name="chart" className="size-4 shrink-0 text-brand-600" />
                  <span className="min-w-0">
                    <span className="block truncate font-medium">{chart.name}</span>
                    <span className="block truncate text-xs text-muted">
                      {[t(`charts.types.${chart.config.type}`), chart.dataset_name].join(" · ")}
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>
      <div className="grid gap-8 lg:grid-cols-2">
        <Section
          title={t("projects.analysesIn")}
          action={<TextLink href={`/history?project_id=${id}`}>{t("common.viewAll")}</TextLink>}
        >
          {!runs.ok ? (
            failed
          ) : runs.data.items.length === 0 ? (
            <EmptyState icon="history" title={t("history.emptyTitle")} body={t("history.emptyBody")} />
          ) : (
            <AnalysisList runs={runs.data.items} />
          )}
        </Section>
        <Section title={t("projects.activityIn")}>
          {!activity.ok ? (
            failed
          ) : activity.data.items.length === 0 ? (
            <EmptyState icon="history" title={t("workspace.activityTitle")} body={t("workspace.activityEmpty")} />
          ) : (
            <ActivityFeed items={activity.data.items} />
          )}
        </Section>
      </div>
    </>
  );
}
