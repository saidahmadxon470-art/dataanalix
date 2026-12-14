import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { PageHeader, Section } from "@/components/card";
import { DatasetCard } from "@/components/cards";
import { EmptyState, ErrorState } from "@/components/states";
import { UploadPanel } from "@/components/upload-panel";
import { TextLink } from "@/components/ui";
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

  return (
    <>
      <TextLink href="/projects">← {t("projects.title")}</TextLink>
      <PageHeader title={project.data.name} description={project.data.description ?? undefined} />
      <Section title={t("dashboard.upload")}>
        <UploadPanel projects={[project.data]} />
      </Section>
      <Section title={t("projects.datasetsIn")}>
        {!datasets.ok ? (
          <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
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
    </>
  );
}
