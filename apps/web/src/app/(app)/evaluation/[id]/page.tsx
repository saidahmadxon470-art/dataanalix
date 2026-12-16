import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getFormatter, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, PageHeader, Section } from "@/components/card";
import { ErrorState } from "@/components/states";
import { api } from "@/lib/api";
import { BREAKDOWNS, SUITES, isMetric, ordered, percent } from "@/lib/evaluation";
import { isUuid } from "@/lib/format";
import { one, query } from "@/lib/list-query";
import type { EvaluationResult, EvaluationRun } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("evaluation"))("runTitle") };
}

const control = "rounded-lg border border-field bg-surface px-3 py-2 text-sm text-ink";
const cell = "px-4 py-2 text-left align-top";
const STATUSES = ["not_passed", "passed", "failed", "error"] as const;
const ratio = (rate: { passed: number; total: number }) => `${rate.passed}/${rate.total}`;

export default async function RunPage({ params, searchParams }: PageProps<"/evaluation/[id]">) {
  const [{ id }, raw] = await Promise.all([params, searchParams]);
  if (!isUuid(id)) notFound();
  const pick = (name: string, allowed: readonly string[]) =>
    allowed.includes(one(raw, name)) ? one(raw, name) : "";
  const status = one(raw, "status") === "" ? "not_passed" : pick("status", [...STATUSES, "all"]);
  const language = pick("language", ["en", "uz"]);
  const suite = pick("suite", SUITES);
  const category = one(raw, "category").trim().slice(0, 40);
  const [t, format, run, results] = await Promise.all([
    getTranslations("evaluation"),
    getFormatter(),
    api<EvaluationRun>(`/evaluation/runs/${id}`),
    api<EvaluationResult[]>(
      `/evaluation/runs/${id}/results${query({
        status: status === "all" ? "" : status,
        language,
        suite,
        category,
      })}`,
    ),
  ]);
  if (!run.ok && run.status === 404) notFound();
  if (!run.ok || !results.ok) {
    const common = await getTranslations();
    return <ErrorState message={common("errors.unavailable")} retry={common("common.retry")} />;
  }
  const { meta, summary } = run.data;
  const limits = new Map(summary.thresholds.map((item) => [item.metric, item]));
  const usage = (meta.usage ?? {}) as Record<string, number | null>;
  const facts: [string, string][] = [
    [t("mode"), t(`mode_${run.data.mode}`)],
    [t("model"), `${run.data.provider} / ${run.data.model ?? "-"}`],
    [t("started"), format.dateTime(new Date(run.data.started_at), "time")],
    [t("datasetVersionLabel"), `${run.data.dataset_version} (${String(meta.dataset_hash)})`],
    [t("promptVersion"), String(meta.prompt_version)],
    [t("knowledgeVersion"), String(meta.knowledge_version)],
    [t("digest"), String(meta.digest)],
    [t("totalTime"), t("milliseconds", { ms: Number(summary.performance.total_ms ?? 0) })],
    [t("p95Time"), t("milliseconds", { ms: Number(summary.performance.p95_ms ?? 0) })],
  ];
  if (run.data.mode === "real") {
    facts.push([t("calls"), String(usage.calls ?? 0)]);
    facts.push([t("tokens"), `${usage.input_tokens ?? 0} / ${usage.output_tokens ?? 0}`]);
    facts.push([
      t("cost"),
      usage.estimated_cost_usd === null ? t("costUnknown") : `$${usage.estimated_cost_usd}`,
    ]);
  }

  return (
    <>
      <Link href="/evaluation" className="text-sm text-muted underline">
        {t("back")}
      </Link>
      <PageHeader
        title={run.data.label || t("runTitle")}
        description={t("passedOf", { passed: run.data.passed, total: run.data.total })}
        actions={
          <a href={`/api/evaluation/${id}/export`} className={buttonClass("secondary")}>
            {t("export")}
          </a>
        }
      />
      <Card className="border-amber-200 !bg-amber-50 text-sm">
        {run.data.mode === "scripted" ? t("limitScripted") : t("limitReal")}
      </Card>
      <Card>
        <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
          {facts.map(([name, value]) => (
            <div key={name}>
              <dt className="text-xs text-muted">{name}</dt>
              <dd className="break-words">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>

      <Section title={t("metrics")}>
        <Card className="overflow-x-auto !p-0">
          <table className="w-full text-sm">
            <thead className="text-xs text-muted">
              <tr>
                {(["metric", "value", "checks", "interval", "minimum"] as const).map((name) => (
                  <th key={name} scope="col" className={cell}>
                    {t(name)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {ordered(summary.metrics).map(([name, rate]) => {
                const limit = limits.get(name);
                return (
                  <tr key={name}>
                    <th scope="row" className={`${cell} font-medium`}>
                      {isMetric(name) ? t(`metric_${name}`) : name}
                    </th>
                    <td className={cell}>
                      {rate.value === null ? t("notMeasured") : percent(rate.value)}
                    </td>
                    <td className={cell}>{ratio(rate)}</td>
                    <td className={cell}>
                      {rate.interval ? rate.interval.map(percent).join(" – ") : "-"}
                    </td>
                    <td className={cell}>
                      {limit ? (
                        <span title={limit.why} className="flex items-center gap-2">
                          {percent(limit.minimum)}
                          {limit.ok === false && <Badge tone="bad">{t("below")}</Badge>}
                        </span>
                      ) : (
                        "-"
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      </Section>

      <Section title={t("breakdown")}>
        <div className="grid gap-4 lg:grid-cols-3">
          {BREAKDOWNS.map((key) => (
            <Card key={key} className="text-sm">
              <h3 className="mb-2 font-semibold">{t(`by_${key}`)}</h3>
              <ul className="flex flex-col gap-1">
                {Object.entries(summary.breakdown[key] ?? {}).map(([name, rate]) => (
                  <li key={name} className="flex justify-between gap-3">
                    <span className="truncate">{name}</span>
                    <span className={rate.passed === rate.total ? "text-muted" : "font-semibold text-red-800"}>
                      {ratio(rate)}
                    </span>
                  </li>
                ))}
              </ul>
            </Card>
          ))}
        </div>
      </Section>

      <Section title={t("cases")}>
        <form method="get" action={`/evaluation/${id}`} className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            {t("status")}
            <select name="status" defaultValue={status} className={control}>
              <option value="all">{t("all")}</option>
              {STATUSES.map((value) => (
                <option key={value} value={value}>
                  {t(`status_${value}`)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            {t("suite")}
            <select name="suite" defaultValue={suite} className={control}>
              <option value="">{t("all")}</option>
              {SUITES.map((value) => (
                <option key={value} value={value}>
                  {t(`suite_${value}`)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            {t("language")}
            <select name="language" defaultValue={language} className={control}>
              <option value="">{t("all")}</option>
              <option value="en">{t("lang_en")}</option>
              <option value="uz">{t("lang_uz")}</option>
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            {t("category")}
            <input name="category" defaultValue={category} maxLength={40} className={control} />
          </label>
          <button type="submit" className={buttonClass("secondary")}>
            {t("apply")}
          </button>
        </form>
        {results.data.length === 0 ? (
          <Card className="text-sm text-muted">{t("noCases")}</Card>
        ) : (
          <Card className="!p-0">
            <ul className="divide-y divide-line">
              {results.data.map((item) => (
                <li key={item.case_id} className="px-4 py-3 text-sm">
                  <details>
                    <summary className="flex cursor-pointer flex-wrap items-center gap-2">
                      <Badge tone={item.status === "passed" ? "good" : "bad"}>
                        {t(`status_${item.status}`)}
                      </Badge>
                      <span className="font-mono text-xs">{item.case_id}</span>
                      <span className="min-w-0 flex-1 truncate">{item.question}</span>
                      <span className="text-xs text-muted">
                        {[
                          item.category,
                          item.language,
                          ...item.checks.filter((check) => !check.ok).map((check) => check.name),
                        ].join(" · ")}
                      </span>
                    </summary>
                    <pre className="mt-2 max-h-80 overflow-auto rounded-lg bg-canvas p-3 text-xs">
                      {JSON.stringify({ checks: item.checks, detail: item.detail }, null, 2)}
                    </pre>
                  </details>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </Section>
    </>
  );
}
