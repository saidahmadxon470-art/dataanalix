import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { PageHeader } from "@/components/card";
import { AnalysisList } from "@/components/cards";
import { ListFilters, Pager } from "@/components/list-tools";
import { EmptyState, ErrorState } from "@/components/states";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import { PAGE_SIZE, choice, dateOf, offsetOf, one, query } from "@/lib/list-query";
import type { AnalysisRunListItem, Page } from "@dataanalix/shared-types";

const OUTCOMES = ["all", "succeeded", "failed", "unfinished"] as const;
const SORTS = ["created", "operation"] as const;
// The operations a run can have: the analyses of the engine, and cleaning.
const OPERATIONS = [
  "clean", "summary", "frequency", "aggregate", "ratio", "ranking", "compare", "rows",
  "trend", "outliers", "distribution", "correlation", "crosstab",
] as const;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("history"))("title") };
}

export default async function HistoryPage({ searchParams }: PageProps<"/history">) {
  await requireUser();
  const raw = await searchParams;
  const q = one(raw, "q").trim().slice(0, 100);
  const outcome = choice(raw, "outcome", OUTCOMES);
  const sort = choice(raw, "sort", SORTS);
  const operation = (OPERATIONS as readonly string[]).includes(one(raw, "operation"))
    ? one(raw, "operation")
    : "";
  const since = dateOf(raw, "since");
  const until = dateOf(raw, "until");
  const projectId = isUuid(one(raw, "project_id")) ? one(raw, "project_id") : "";
  const offset = offsetOf(raw);
  const filters = {
    q,
    outcome: outcome === "all" ? "" : outcome,
    operation,
    since,
    until,
    project_id: projectId,
    sort: sort === "created" ? "" : sort,
  };

  const [t, runs] = await Promise.all([
    getTranslations(),
    api<Page<AnalysisRunListItem>>(
      `/analysis-runs${query({ limit: PAGE_SIZE, offset, ...filters, desc: sort === "operation" ? "false" : "true" })}`,
    ),
  ]);
  const filtered = Object.values({ ...filters, sort: "" }).some(Boolean);
  const outcomeHref = (value: (typeof OUTCOMES)[number]) =>
    `/history${query({ ...filters, outcome: value === "all" ? "" : value })}`;

  return (
    <>
      <PageHeader title={t("history.title")} description={t("history.intro")} />
      <nav aria-label={t("history.title")} className="flex flex-wrap gap-2">
        {OUTCOMES.map((value) => (
          <Link
            key={value}
            href={outcomeHref(value)}
            aria-current={value === outcome ? "page" : undefined}
            className={`rounded-full border px-3 py-1 text-sm ${
              value === outcome
                ? "border-brand-600 bg-brand-50 font-medium text-brand-700"
                : "border-line bg-surface text-muted hover:border-brand-600"
            }`}
          >
            {t(`history.outcome.${value}`)}
          </Link>
        ))}
      </nav>
      <ListFilters
        action="/history"
        q={q}
        placeholder={t("history.searchPlaceholder")}
        active={filtered || sort !== "created"}
        hidden={{ outcome: outcome === "all" ? "" : outcome, project_id: projectId }}
        selects={[
          {
            name: "operation",
            label: t("history.operation"),
            value: operation,
            options: [
              { value: "", label: t("history.anyOperation") },
              ...OPERATIONS.map((value) => ({
                value,
                label: value === "clean" ? t("history.cleaning") : t(`history.operations.${value}`),
              })),
            ],
          },
          {
            name: "sort",
            label: t("workspace.sortBy"),
            value: sort,
            options: SORTS.map((value) => ({ value, label: t(`history.sort.${value}`) })),
          },
        ]}
        dates={[
          { name: "since", label: t("history.from"), value: since },
          { name: "until", label: t("history.to"), value: until },
        ]}
      />
      {!runs.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : runs.data.items.length === 0 ? (
        filtered ? (
          <EmptyState icon="history" title={t("workspace.noMatchTitle")} body={t("workspace.noMatchBody")} />
        ) : (
          <EmptyState icon="history" title={t("history.emptyTitle")} body={t("history.emptyBody")} />
        )
      ) : (
        <>
          <AnalysisList runs={runs.data.items} />
          <Pager
            total={runs.data.total ?? runs.data.items.length}
            offset={offset}
            shown={runs.data.items.length}
            limit={PAGE_SIZE}
            href={(next) => `/history${query({ ...filters, offset: next })}`}
          />
        </>
      )}
    </>
  );
}
