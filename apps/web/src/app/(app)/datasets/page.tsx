import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { PageHeader, Section } from "@/components/card";
import { DatasetCard } from "@/components/cards";
import { EmptyState, ErrorState } from "@/components/states";
import { UploadPanel } from "@/components/upload-panel";
import { requireUser } from "@/lib/auth/session";
import { getDatasets, getProjects } from "@/lib/data";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("datasets"))("title") };
}

export default async function DatasetsPage() {
  await requireUser();
  const [t, datasets, projects] = await Promise.all([
    getTranslations(),
    getDatasets(),
    getProjects(),
  ]);
  const projectNames = new Map(projects.ok ? projects.data.items.map((p) => [p.id, p.name]) : []);

  return (
    <>
      <PageHeader title={t("datasets.title")} description={t("datasets.intro")} />
      <Section title={t("dashboard.upload")}>
        {projects.ok ? (
          <UploadPanel projects={projects.data.items} />
        ) : (
          <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
        )}
      </Section>
      {!datasets.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : datasets.data.items.length === 0 ? (
        <EmptyState icon="datasets" title={t("datasets.emptyTitle")} body={t("datasets.emptyBody")} />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {datasets.data.items.map((dataset) => (
            <DatasetCard
              key={dataset.id}
              dataset={dataset}
              project={projectNames.get(dataset.project_id)}
            />
          ))}
        </div>
      )}
    </>
  );
}
