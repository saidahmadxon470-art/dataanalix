import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { Card, PageHeader, Section } from "@/components/card";
import { FileList } from "@/components/cards";
import { ProjectActions } from "@/components/project-actions";
import { Row, Rows } from "@/components/rows";
import { ErrorState } from "@/components/states";
import { BackLink } from "@/components/ui";
import { UploadPanel } from "@/components/upload-panel";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type { Dataset, Page, Project } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("projects"))("title") };
}

export default async function ProjectPage({ params }: PageProps<"/projects/[id]">) {
  await requireUser();
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const [t, project, datasets] = await Promise.all([
    getTranslations(),
    api<Project>(`/projects/${id}`),
    api<Page<Dataset>>(`/projects/${id}/datasets?limit=100`),
  ]);
  if (!project.ok) {
    // Someone else's project looks exactly like one that does not exist.
    if (project.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const { data } = project;
  return (
    <>
      <BackLink href="/projects">{t("projects.title")}</BackLink>
      <PageHeader
        title={data.name}
        description={data.description ?? undefined}
        actions={<ProjectActions project={data} />}
      />
      <Card>
        <UploadPanel projects={[data]} open="file" />
      </Card>
      {!datasets.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : (
        datasets.data.items.length > 0 && (
          <Section title={t("projects.datasetsIn")}>
            <FileList files={datasets.data.items} />
          </Section>
        )
      )}
      {(data.charts > 0 || data.analyses > 0) && (
        <Rows>
          {data.charts > 0 && (
            <Row
              href={`/charts?project_id=${id}`}
              icon="chart"
              title={t("projects.chartsIn")}
              note={t("projects.chartCount", { count: data.charts })}
            />
          )}
          {data.analyses > 0 && (
            <Row
              href={`/history?project_id=${id}`}
              icon="history"
              title={t("projects.analysesIn")}
              note={t("projects.analysisCount", { count: data.analyses })}
            />
          )}
        </Rows>
      )}
    </>
  );
}
