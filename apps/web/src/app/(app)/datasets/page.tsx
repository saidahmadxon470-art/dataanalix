import type { Metadata } from "next";

import { buttonClass } from "@/components/button";
import { PageHeader } from "@/components/card";
import { DatasetCard } from "@/components/cards";
import { Icon } from "@/components/icons";
import { EmptyState, ErrorState } from "@/components/states";
import { requireUser } from "@/lib/auth/session";
import { getDatasets, getProjects } from "@/lib/data";
import { getDictionary, getLocale } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getDictionary()).datasets.title };
}

export default async function DatasetsPage() {
  await requireUser();
  const [t, locale, datasets, projects] = await Promise.all([
    getDictionary(),
    getLocale(),
    getDatasets(),
    getProjects(),
  ]);
  const projectNames = new Map(projects.ok ? projects.data.items.map((p) => [p.id, p.name]) : []);

  return (
    <>
      <PageHeader
        title={t.datasets.title}
        description={t.datasets.intro}
        actions={
          <button disabled className={buttonClass("secondary")}>
            <Icon name="upload" className="size-4" />
            {t.dashboard.upload}
            <span className="text-xs font-normal">({t.common.soon})</span>
          </button>
        }
      />
      {!datasets.ok ? (
        <ErrorState message={t.errors.unavailable} retry={t.common.retry} />
      ) : datasets.data.items.length === 0 ? (
        <EmptyState icon="datasets" title={t.datasets.emptyTitle} body={t.datasets.emptyBody} />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {datasets.data.items.map((dataset) => (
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
    </>
  );
}
