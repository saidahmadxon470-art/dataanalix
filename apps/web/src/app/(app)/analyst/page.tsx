import type { Metadata } from "next";
import Link from "next/link";
import { getFormatter, getTranslations } from "next-intl/server";

import { AnalystAsk } from "@/components/analyst-ask";
import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, PageHeader, Section } from "@/components/card";
import { EmptyState, ErrorState } from "@/components/states";
import { requireUser } from "@/lib/auth/session";
import { getAIStatus, getConversations, getDatasets } from "@/lib/data";
import { isUuid } from "@/lib/format";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("analyst"))("title") };
}

export default async function AnalystPage({ searchParams }: PageProps<"/analyst">) {
  await requireUser();
  const [t, format, params, datasets, conversations, status] = await Promise.all([
    getTranslations(),
    getFormatter(),
    searchParams,
    getDatasets(),
    getConversations(),
    getAIStatus(),
  ]);
  const ready = datasets.ok ? datasets.data.items.filter((d) => d.status === "ready") : [];
  // Only a dataset from the caller's own list can be preselected, whatever the address says.
  const wanted = typeof params.dataset === "string" && isUuid(params.dataset) ? params.dataset : "";
  const selected = ready.find((d) => d.id === wanted)?.id ?? "";
  const available = status.ok && status.data.available;
  const optionLabel = (d: (typeof ready)[number]) =>
    `${d.project_name} / ${d.name} (${d.parent_id ? t("analyst.cleaned") : t("analyst.original")})`;

  return (
    <>
      <PageHeader title={t("analyst.title")} description={t("analyst.intro")} />
      {!datasets.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : ready.length === 0 ? (
        <EmptyState icon="datasets" title={t("datasets.emptyTitle")} body={t("analyst.noDatasets")} />
      ) : (
        <Section title={t("analyst.newTitle")}>
          <Card className="flex flex-col gap-4">
            {!available && (
              <p role="status" className="text-sm text-amber-800">
                {t("analyst.notConfigured")}
              </p>
            )}
            <AnalystAsk disabled={!available}>
              <label className="flex flex-col gap-1.5 text-sm font-medium">
                {t("analyst.dataset")}
                <select
                  name="datasetId"
                  required
                  defaultValue={selected}
                  className="w-full rounded-lg border border-field bg-surface px-3 py-2 text-base font-normal"
                >
                  <option value="" disabled>
                    {t("analyst.choose")}
                  </option>
                  {ready.map((dataset) => (
                    <option key={dataset.id} value={dataset.id}>
                      {optionLabel(dataset)}
                    </option>
                  ))}
                </select>
              </label>
            </AnalystAsk>
          </Card>
        </Section>
      )}

      <Section title={t("analyst.history")}>
        {!conversations.ok ? (
          <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
        ) : conversations.data.items.length === 0 ? (
          <p className="text-sm text-muted">{t("analyst.noHistory")}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {conversations.data.items.map((c) => (
              <li key={c.id}>
                <Card className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex min-w-0 flex-col gap-1">
                    <span className="font-medium break-words">{c.title}</span>
                    <span className="flex flex-wrap items-center gap-2 text-xs text-muted">
                      <span className="break-words">{c.dataset_name}</span>
                      {c.dataset_is_cleaned !== null && (
                        <Badge tone={c.dataset_is_cleaned ? "brand" : "neutral"}>
                          {c.dataset_is_cleaned ? t("analyst.cleaned") : t("analyst.original")}
                        </Badge>
                      )}
                      <span>{t("analyst.questions", { count: c.questions })}</span>
                      <span>{format.dateTime(new Date(c.updated_at), "date")}</span>
                    </span>
                  </div>
                  <Link href={`/analyst/${c.id}`} className={buttonClass("secondary")}>
                    {t("analyst.open")}
                  </Link>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </>
  );
}
