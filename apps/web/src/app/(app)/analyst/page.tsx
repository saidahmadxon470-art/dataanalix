import type { Metadata } from "next";
import { getFormatter, getTranslations } from "next-intl/server";

import { AINotice } from "@/components/ai-notice";
import { AnalystAsk } from "@/components/analyst-ask";
import { Card, PageHeader, Section } from "@/components/card";
import { Row, Rows } from "@/components/rows";
import { EmptyState, ErrorState } from "@/components/states";
import { Notice } from "@/components/ui";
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
  // Only a file from the caller's own list can be chosen, whatever the address says.
  const wanted = typeof params.dataset === "string" && isUuid(params.dataset) ? params.dataset : "";
  const selected = (ready.find((d) => d.id === wanted) ?? ready[0])?.id ?? "";
  const available = status.ok && status.data.available;
  const twice = new Set(ready.map((d) => d.name)).size < ready.length;
  const optionLabel = (d: (typeof ready)[number]) => {
    const name = twice ? `${d.name} (${d.project_name})` : d.name;
    return d.parent_id ? `${name}, ${t("analyst.cleaned")}` : name;
  };

  return (
    <>
      <PageHeader title={t("analyst.title")} description={t("analyst.intro")} />
      {!available && <Notice>{t("analyst.notConfigured")}</Notice>}
      {!datasets.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : ready.length === 0 ? (
        <EmptyState icon="analyst" title={t("datasets.emptyTitle")} body={t("analyst.noDatasets")} />
      ) : (
        <Card className="flex flex-col gap-4">
          <AnalystAsk
            disabled={!available}
            datasets={ready.map((d) => ({ id: d.id, label: optionLabel(d) }))}
            selected={selected}
            examples={(["example1", "example2", "example3"] as const).map((key) => t(`desk.${key}`))}
          />
          {available && <AINotice free={status.data.free_service} />}
        </Card>
      )}

      <Section title={t("analyst.history")}>
        {!conversations.ok ? (
          <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
        ) : conversations.data.items.length === 0 ? (
          <p className="px-1 text-muted">{t("analyst.noHistory")}</p>
        ) : (
          <Rows label={t("analyst.history")}>
            {conversations.data.items.map((c) => (
              <Row
                key={c.id}
                href={`/analyst/${c.id}`}
                icon="message"
                title={c.title}
                note={t("analyst.lineNote", {
                  name: c.dataset_name ?? t("history.fileGone"),
                  date: format.dateTime(new Date(c.updated_at), "date"),
                })}
              />
            ))}
          </Rows>
        )}
      </Section>
    </>
  );
}
