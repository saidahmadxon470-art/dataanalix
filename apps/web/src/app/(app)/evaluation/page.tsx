import type { Metadata } from "next";
import Link from "next/link";
import { getFormatter, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, PageHeader } from "@/components/card";
import { Pager } from "@/components/list-tools";
import { EmptyState, ErrorState } from "@/components/states";
import { api } from "@/lib/api";
import { PAGE_SIZE, offsetOf, one, query } from "@/lib/list-query";
import type { EvaluationRunItem, Page } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("evaluation"))("title") };
}

const control = "rounded-lg border border-field bg-surface px-3 py-2 text-sm text-ink";

export default async function EvaluationPage({ searchParams }: PageProps<"/evaluation">) {
  const raw = await searchParams;
  const mode = ["scripted", "real"].includes(one(raw, "mode")) ? one(raw, "mode") : "";
  const model = one(raw, "model").trim().slice(0, 120);
  const offset = offsetOf(raw);
  const [t, format, runs] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<Page<EvaluationRunItem>>(
      `/evaluation/runs${query({ limit: PAGE_SIZE, offset, mode, model })}`,
    ),
  ]);
  if (!runs.ok) {
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const items = runs.data.items;
  const describe = (run: EvaluationRunItem) =>
    `${format.dateTime(new Date(run.started_at), "time")} · ${run.model ?? run.provider}${
      run.label ? ` · ${run.label}` : ""
    }`;

  return (
    <>
      <PageHeader title={t("evaluation.title")} description={t("evaluation.intro")} />
      <form method="get" action="/evaluation" className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-xs font-medium text-muted">
          {t("evaluation.mode")}
          <select name="mode" defaultValue={mode} className={control}>
            <option value="">{t("evaluation.all")}</option>
            <option value="scripted">{t("evaluation.mode_scripted")}</option>
            <option value="real">{t("evaluation.mode_real")}</option>
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-muted">
          {t("evaluation.model")}
          <input name="model" defaultValue={model} maxLength={120} className={control} />
        </label>
        <button type="submit" className={buttonClass("secondary")}>
          {t("evaluation.apply")}
        </button>
      </form>

      {items.length === 0 ? (
        <EmptyState icon="chart" title={t("evaluation.noneTitle")} body={t("evaluation.none")} />
      ) : (
        <>
          {items.length > 1 && (
            <Card>
              <form method="get" action="/evaluation/compare" className="flex flex-wrap items-end gap-3">
                {(["base", "other"] as const).map((name, at) => (
                  <label key={name} className="flex min-w-60 flex-1 flex-col gap-1 text-xs font-medium text-muted">
                    {t(`evaluation.${name}`)}
                    <select name={name} defaultValue={items[at === 0 ? 1 : 0]?.id} className={control}>
                      {items.map((run) => (
                        <option key={run.id} value={run.id}>
                          {describe(run)}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
                <button type="submit" className={buttonClass("primary")}>
                  {t("evaluation.compare")}
                </button>
              </form>
            </Card>
          )}
          <Card className="!p-0">
            <ul className="divide-y divide-line">
              {items.map((run) => (
                <li key={run.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <span className="min-w-0 flex-1">
                    <Link href={`/evaluation/${run.id}`} className="block truncate font-medium hover:underline">
                      {describe(run)}
                    </Link>
                    <span className="block text-xs text-muted">
                      {t("evaluation.datasetVersion", { version: run.dataset_version })}
                    </span>
                  </span>
                  <Badge tone={run.mode === "real" ? "brand" : "neutral"}>
                    {t(`evaluation.mode_${run.mode}`)}
                  </Badge>
                  <Badge tone={run.passed === run.total ? "good" : "wait"}>
                    {t("evaluation.passedOf", { passed: run.passed, total: run.total })}
                  </Badge>
                </li>
              ))}
            </ul>
          </Card>
          <Pager
            total={runs.data.total ?? items.length}
            offset={offset}
            shown={items.length}
            limit={PAGE_SIZE}
            href={(next) => `/evaluation${query({ mode, model, offset: next })}`}
          />
        </>
      )}
    </>
  );
}
