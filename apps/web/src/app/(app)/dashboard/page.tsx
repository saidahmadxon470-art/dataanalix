import type { Metadata } from "next";
import Link from "next/link";

import { buttonClass } from "@/components/button";
import { PageHeader, Section } from "@/components/card";
import { AnalysisList, DatasetCard, ProjectCard, StatCard } from "@/components/cards";
import { Icon } from "@/components/icons";
import { NewProject } from "@/components/new-project";
import { EmptyState, ErrorState } from "@/components/states";
import { Notice, TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getDatasets, getProfile, getProjects, getWorkspaces } from "@/lib/data";
import { getDictionary, getLocale } from "@/lib/i18n/server";
import type { AnalysisRun, Overview, Page } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getDictionary()).dashboard.title };
}

export default async function DashboardPage({ searchParams }: PageProps<"/dashboard">) {
  await requireUser();
  const [t, locale, params, profile, overview, workspaces, projects, datasets, runs] =
    await Promise.all([
      getDictionary(),
      getLocale(),
      searchParams,
      getProfile(),
      api<Overview>("/overview"),
      getWorkspaces(),
      getProjects(),
      getDatasets(),
      api<Page<AnalysisRun>>("/analysis-runs?limit=5"),
    ]);
  const name = profile.ok ? profile.data.full_name : null;
  const viewAll = (href: string) => <TextLink href={href}>{t.common.viewAll}</TextLink>;
  const failed = <ErrorState message={t.errors.unavailable} retry={t.common.retry} />;
  const projectNames = new Map(projects.ok ? projects.data.items.map((p) => [p.id, p.name]) : []);
  const datasetNames = new Map(datasets.ok ? datasets.data.items.map((d) => [d.id, d.name]) : []);

  return (
    <>
      {params.notice === "password-updated" && <Notice>{t.reset.done}</Notice>}
      <PageHeader
        title={`${t.dashboard.greeting}${name ? `, ${name}` : ""}`}
        description={t.dashboard.intro}
      />

      <Section title={t.dashboard.quickActions}>
        <div className="flex flex-wrap gap-2">
          <NewProject t={t} workspaces={workspaces.ok ? workspaces.data.items : []} />
          <button disabled className={buttonClass("secondary")}>
            <Icon name="upload" className="size-4" />
            {t.dashboard.upload}
            <span className="text-xs font-normal">({t.common.soon})</span>
          </button>
          <button disabled className={buttonClass("secondary")}>
            <Icon name="chart" className="size-4" />
            {t.dashboard.newAnalysis}
            <span className="text-xs font-normal">({t.common.soon})</span>
          </button>
          <Link href="/analyst" className={buttonClass("secondary")}>
            <Icon name="analyst" className="size-4" />
            {t.dashboard.openAnalyst}
          </Link>
        </div>
      </Section>

      <Section title={t.dashboard.usage}>
        {overview.ok ? (
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard
              label={t.nav.projects}
              value={overview.data.projects}
              icon="projects"
              href="/projects"
            />
            <StatCard
              label={t.nav.datasets}
              value={overview.data.datasets}
              icon="datasets"
              href="/datasets"
            />
            <StatCard
              label={t.dashboard.analyses}
              value={overview.data.analysis_runs}
              icon="history"
              href="/history"
            />
            <StatCard
              label={t.dashboard.aiUsage}
              value={t.dashboard.notTracked}
              icon="analyst"
              muted
            />
          </div>
        ) : (
          failed
        )}
        <p className="text-xs text-muted">{t.dashboard.usageNote}</p>
      </Section>

      <Section title={t.dashboard.recentProjects} action={viewAll("/projects")}>
        {!projects.ok ? (
          failed
        ) : projects.data.items.length === 0 ? (
          <EmptyState icon="projects" title={t.projects.emptyTitle} body={t.projects.emptyBody} />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {projects.data.items.slice(0, 3).map((project) => (
              <ProjectCard key={project.id} project={project} t={t} locale={locale} />
            ))}
          </div>
        )}
      </Section>

      <div className="grid gap-8 lg:grid-cols-2">
        <Section title={t.dashboard.recentDatasets} action={viewAll("/datasets")}>
          {!datasets.ok ? (
            failed
          ) : datasets.data.items.length === 0 ? (
            <EmptyState icon="datasets" title={t.datasets.emptyTitle} body={t.datasets.emptyBody} />
          ) : (
            <div className="flex flex-col gap-3">
              {datasets.data.items.slice(0, 4).map((dataset) => (
                <DatasetCard
                  key={dataset.id}
                  dataset={dataset}
                  project={projectNames.get(dataset.project_id)}
                  t={t}
                  locale={locale}
                />
              ))}
            </div>
          )}
        </Section>

        <Section title={t.dashboard.recentAnalyses} action={viewAll("/history")}>
          {!runs.ok ? (
            failed
          ) : runs.data.items.length === 0 ? (
            <EmptyState icon="history" title={t.history.emptyTitle} body={t.history.emptyBody} />
          ) : (
            <AnalysisList runs={runs.data.items} datasets={datasetNames} t={t} locale={locale} />
          )}
        </Section>
      </div>
    </>
  );
}
