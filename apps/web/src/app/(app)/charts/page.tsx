import type { Metadata } from "next";
import Link from "next/link";
import { getFormatter, getTranslations } from "next-intl/server";

import { buttonClass } from "@/components/button";
import { Card, PageHeader } from "@/components/card";
import { Icon } from "@/components/icons";
import { EmptyState, ErrorState } from "@/components/states";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getDatasets } from "@/lib/data";
import type { Chart, Page } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("charts"))("title") };
}

export default async function ChartsPage() {
  await requireUser();
  const [t, format, charts, datasets] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<Page<Chart>>("/charts?limit=100"),
    getDatasets(),
  ]);
  if (!charts.ok) {
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const names = new Map(datasets.ok ? datasets.data.items.map((d) => [d.id, d.name]) : []);
  const create = (
    <Link href="/charts/new" className={buttonClass("primary")}>
      <Icon name="plus" className="size-4" />
      {t("charts.new")}
    </Link>
  );

  return (
    <>
      <PageHeader
        title={t("charts.title")}
        description={t("charts.intro")}
        actions={charts.data.items.length ? create : undefined}
      />
      {charts.data.items.length === 0 ? (
        <EmptyState
          icon="chart"
          title={t("charts.noneTitle")}
          body={t("charts.none")}
          action={create}
        />
      ) : (
        <Card className="!p-0">
          <ul className="divide-y divide-line">
            {charts.data.items.map((chart) => (
              <li key={chart.id} className="flex items-center gap-4 px-4 py-3">
                <Icon name="chart" className="size-4 text-brand-600" />
                <span className="min-w-0 flex-1">
                  <Link
                    href={`/charts/${chart.id}`}
                    className="block truncate font-medium hover:underline"
                  >
                    {chart.name}
                  </Link>
                  <span className="block truncate text-xs text-muted">
                    {[
                      t(`charts.types.${chart.config.type}`),
                      names.get(chart.dataset_id),
                      format.dateTime(new Date(chart.updated_at), "date"),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
