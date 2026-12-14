import type { Metadata } from "next";

import { PageHeader } from "@/components/card";
import { AnalysisList } from "@/components/cards";
import { EmptyState, ErrorState } from "@/components/states";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getDatasets } from "@/lib/data";
import { getDictionary, getLocale } from "@/lib/i18n/server";
import type { AnalysisRun, Page } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getDictionary()).history.title };
}

export default async function HistoryPage() {
  await requireUser();
  const [t, locale, runs, datasets] = await Promise.all([
    getDictionary(),
    getLocale(),
    api<Page<AnalysisRun>>("/analysis-runs?limit=100"),
    getDatasets(),
  ]);
  const names = new Map(datasets.ok ? datasets.data.items.map((d) => [d.id, d.name]) : []);

  return (
    <>
      <PageHeader title={t.history.title} description={t.history.intro} />
      {!runs.ok ? (
        <ErrorState message={t.errors.unavailable} retry={t.common.retry} />
      ) : runs.data.items.length === 0 ? (
        <EmptyState icon="history" title={t.history.emptyTitle} body={t.history.emptyBody} />
      ) : (
        <AnalysisList runs={runs.data.items} datasets={names} t={t} locale={locale} />
      )}
    </>
  );
}
