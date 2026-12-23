import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { buttonClass } from "@/components/button";
import { Card, PageHeader, Section } from "@/components/card";
import { ActivityFeed, AnalysisList, DatasetCard, ProjectCard, StatCard } from "@/components/cards";
import { Icon } from "@/components/icons";
import { NewProject } from "@/components/new-project";
import { EmptyState, ErrorState } from "@/components/states";
import { Notice, TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getDatasets, getProfile, getProjects, getWorkspaces } from "@/lib/data";
import type { ActivityItem, AnalysisRunListItem, Overview, Page } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("dashboard"))("title") };
}

export default async function DashboardPage({ searchParams }: PageProps<"/dashboard">) {
  await requireUser();
  const [t, params, profile, overview, workspaces, projects, datasets, runs, activity] =
    await Promise.all([
      getTranslations(),
        searchParams,
      getProfile(),
      api<Overview>("/overview"),
      getWorkspaces(),
      getProjects(),
      getDatasets(),
      api<Page<AnalysisRunListItem>>("/analysis-runs?limit=5"),
      api<Page<ActivityItem>>("/activity?limit=8"),
    ]);
  const name = profile.ok ? profile.data.full_name : null;
  const viewAll = (href: string) => <TextLink href={href}>{t("common.viewAll")}</TextLink>;
  const failed = <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  const projectNames = new Map(projects.ok ? projects.data.items.map((p) => [p.id, p.name]) : []);

  return (
    <>
      {params.notice === "password-updated" && <Notice>{t("reset.done")}</Notice>}
      <PageHeader
        title={name ? t("dashboard.greetingName", { name }) : t("dashboard.greeting")}
        description={t("dashboard.intro")}
      />

      {datasets.ok && datasets.data.items.length === 0 && (
        <Section title={t("onboarding.title")}>
          <Card>
            <ol className="list-decimal space-y-1 pl-5 text-sm">
              <li>{t("onboarding.step1")}</li>
              <li>{t("onboarding.step2")}</li>
              <li>{t("onboarding.step3")}</li>
            </ol>
            <p className="text-sm">
              <TextLink href="/help">{t("onboarding.help")}</TextLink>
            </p>
          </Card>
        </Section>
      )}

      <Section title={t("dashboard.quickActions")}>
        <div className="flex flex-wrap gap-2">
          <NewProject workspaces={workspaces.ok ? workspaces.data.items : []} />
          <Link href="/datasets" className={buttonClass("secondary")}>
            <Icon name="upload" className="size-4" />
            {t("dashboard.upload")}
          </Link>
          <Link href="/analyst" className={buttonClass("secondary")}>
            <Icon name="analyst" className="size-4" />
            {t("dashboard.openAnalyst")}
          </Link>
        </div>
      </Section>

      <Section title={t("dashboard.usage")}>
        {overview.ok ? (
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <StatCard
              label={t("nav.projects")}
              value={overview.data.projects}
              icon="projects"
              href="/projects"
            />
            <StatCard
              label={t("nav.datasets")}
              value={overview.data.datasets}
              icon="datasets"
              href="/datasets"
            />
            <StatCard
              label={t("dashboard.analyses")}
              value={overview.data.analysis_runs}
              icon="history"
              href="/history"
            />
            <StatCard
              label={t("dashboard.charts")}
              value={overview.data.charts}
              icon="chart"
              href="/charts"
            />
            <StatCard
              label={t("dashboard.aiUsage")}
              value={t("dashboard.usageLink")}
              icon="analyst"
              href="/usage"
            />
          </div>
        ) : (
          failed
        )}
        <p className="text-xs text-muted">{t("dashboard.usageNote")}</p>
      </Section>

      <Section title={t("dashboard.recentActivity")}>
        {!activity.ok ? (
          failed
        ) : activity.data.items.length === 0 ? (
          <EmptyState icon="history" title={t("workspace.activityTitle")} body={t("workspace.activityEmpty")} />
        ) : (
          <ActivityFeed items={activity.data.items} />
        )}
      </Section>

      <Section title={t("dashboard.recentProjects")} action={viewAll("/projects")}>
        {!projects.ok ? (
          failed
        ) : projects.data.items.length === 0 ? (
          <EmptyState icon="projects" title={t("projects.emptyTitle")} body={t("projects.emptyBody")} />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {projects.data.items.slice(0, 3).map((project) => (
              <ProjectCard key={project.id} project={project} />
            ))}
          </div>
        )}
      </Section>

      <div className="grid gap-8 lg:grid-cols-2">
        <Section title={t("dashboard.recentDatasets")} action={viewAll("/datasets")}>
          {!datasets.ok ? (
            failed
          ) : datasets.data.items.length === 0 ? (
            <EmptyState icon="datasets" title={t("datasets.emptyTitle")} body={t("datasets.emptyBody")} />
          ) : (
            <div className="flex flex-col gap-3">
              {datasets.data.items.slice(0, 4).map((dataset) => (
                <DatasetCard
                  key={dataset.id}
                  dataset={dataset}
                  project={projectNames.get(dataset.project_id)}
                />
              ))}
            </div>
          )}
        </Section>

        <Section title={t("dashboard.recentAnalyses")} action={viewAll("/history")}>
          {!runs.ok ? (
            failed
          ) : runs.data.items.length === 0 ? (
            <EmptyState icon="history" title={t("history.emptyTitle")} body={t("history.emptyBody")} />
          ) : (
            <AnalysisList runs={runs.data.items} />
          )}
        </Section>
      </div>
    </>
  );
}
