import type { Metadata } from "next";
import Link from "next/link";
import { getFormatter, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, PageHeader } from "@/components/card";
import { Icon } from "@/components/icons";
import { ListFilters, Pager } from "@/components/list-tools";
import { EmptyState, ErrorState } from "@/components/states";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import { PAGE_SIZE, choice, offsetOf, one, query } from "@/lib/list-query";
import type { Chart, Page } from "@dataanalix/shared-types";

const SORTS = ["updated", "created", "name"] as const;
const TYPES = [
  "bar", "hbar", "stacked", "line", "area", "pie", "donut", "scatter", "histogram", "box", "heatmap",
] as const;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("charts"))("title") };
}

export default async function ChartsPage({ searchParams }: PageProps<"/charts">) {
  await requireUser();
  const raw = await searchParams;
  const q = one(raw, "q").trim().slice(0, 100);
  const sort = choice(raw, "sort", SORTS);
  const type = (TYPES as readonly string[]).includes(one(raw, "type")) ? one(raw, "type") : "";
  const projectId = isUuid(one(raw, "project_id")) ? one(raw, "project_id") : "";
  const datasetId = isUuid(one(raw, "dataset_id")) ? one(raw, "dataset_id") : "";
  const offset = offsetOf(raw);
  const [t, format, charts] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<Page<Chart>>(
      `/charts${query({ limit: PAGE_SIZE, offset, q, type, project_id: projectId, dataset_id: datasetId, sort, desc: sort === "name" ? "false" : "true" })}`,
    ),
  ]);
  if (!charts.ok) {
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const filtered = q !== "" || type !== "" || projectId !== "" || datasetId !== "";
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
        actions={charts.data.items.length || filtered ? create : undefined}
      />
      {(charts.data.items.length > 0 || filtered) && (
        <ListFilters
          action="/charts"
          q={q}
          placeholder={t("charts.searchPlaceholder")}
          active={filtered || sort !== "updated"}
          hidden={{ project_id: projectId, dataset_id: datasetId }}
          selects={[
            {
              name: "type",
              label: t("charts.typeLabel"),
              value: type,
              options: [
                { value: "", label: t("charts.typeAll") },
                ...TYPES.map((value) => ({ value, label: t(`charts.types.${value}`) })),
              ],
            },
            {
              name: "sort",
              label: t("workspace.sortBy"),
              value: sort,
              options: [
                { value: "updated", label: t("charts.sortUpdated") },
                { value: "created", label: t("charts.sortCreated") },
                { value: "name", label: t("charts.sortName") },
              ],
            },
          ]}
        />
      )}
      {charts.data.items.length === 0 ? (
        filtered ? (
          <EmptyState icon="chart" title={t("workspace.noMatchTitle")} body={t("workspace.noMatchBody")} />
        ) : (
          <EmptyState icon="chart" title={t("charts.noneTitle")} body={t("charts.none")} action={create} />
        )
      ) : (
        <>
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
                        t("charts.sourceLine", {
                          dataset: chart.dataset_name,
                          project: chart.project_name,
                        }),
                        format.dateTime(new Date(chart.updated_at), "date"),
                      ].join(" · ")}
                    </span>
                  </span>
                  {chart.dataset_status !== "ready" && (
                    <Badge tone="wait">{t("charts.sourceNotReady")}</Badge>
                  )}
                </li>
              ))}
            </ul>
          </Card>
          <Pager
            total={charts.data.total ?? charts.data.items.length}
            offset={offset}
            shown={charts.data.items.length}
            limit={PAGE_SIZE}
            href={(next) => `/charts${query({ q, type, project_id: projectId, dataset_id: datasetId, sort: sort === "updated" ? "" : sort, offset: next })}`}
          />
        </>
      )}
    </>
  );
}
