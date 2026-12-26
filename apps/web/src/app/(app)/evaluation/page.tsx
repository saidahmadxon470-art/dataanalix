import type { Metadata } from "next";
import { getFormatter, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { buttonClass, fieldClass } from "@/components/button";
import { Card, PageHeader } from "@/components/card";
import { Pager } from "@/components/list-tools";
import { Row, Rows } from "@/components/rows";
import { EmptyState, ErrorState } from "@/components/states";
import { api } from "@/lib/api";
import { PAGE_SIZE, offsetOf, one, query } from "@/lib/list-query";
import type { EvaluationRunItem, Page } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("evaluation"))("title") };
}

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
    [run.model ?? run.provider, format.dateTime(new Date(run.started_at), "time"), run.label]
      .filter(Boolean)
      .join(", ");

  return (
    <>
      <PageHeader title={t("evaluation.title")} description={t("evaluation.intro")} />
      <form
        method="get"
        action="/evaluation"
        className="glass flex flex-wrap items-end gap-3 rounded-card p-4"
      >
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          {t("evaluation.mode")}
          <select name="mode" defaultValue={mode} className={fieldClass}>
            <option value="">{t("evaluation.all")}</option>
            <option value="scripted">{t("evaluation.mode_scripted")}</option>
            <option value="real">{t("evaluation.mode_real")}</option>
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          {t("evaluation.model")}
          <input name="model" defaultValue={model} maxLength={120} className={fieldClass} />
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
              <form
                method="get"
                action="/evaluation/compare"
                className="flex flex-wrap items-end gap-3"
              >
                {(["base", "other"] as const).map((name, at) => (
                  <label
                    key={name}
                    className="flex min-w-60 flex-1 flex-col gap-1.5 text-sm font-medium"
                  >
                    {t(`evaluation.${name}`)}
                    <select name={name} defaultValue={items[at === 0 ? 1 : 0]?.id} className={fieldClass}>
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
          <Rows label={t("evaluation.title")}>
            {items.map((run) => (
              <Row
                key={run.id}
                href={`/evaluation/${run.id}`}
                icon="chart"
                title={describe(run)}
                note={[
                  t(`evaluation.mode_${run.mode}`),
                  t("evaluation.datasetVersion", { version: run.dataset_version }),
                ].join(", ")}
                aside={
                  <Badge tone={run.passed === run.total ? "good" : "wait"}>
                    {t("evaluation.passedOf", { passed: run.passed, total: run.total })}
                  </Badge>
                }
              />
            ))}
          </Rows>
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
