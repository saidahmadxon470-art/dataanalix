"use client";

import { useRouter } from "next/navigation";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import {
  choices,
  FILTER_OPS,
  fromConfig,
  initial,
  isDate,
  isLine,
  isSeries,
  isShare,
  possible,
  reconcile,
  toConfig,
  TYPES,
  type Column,
  type FilterOp,
  type Fn,
  type Period,
  type Settings,
} from "@/lib/chart-config";
import { draw, type Words } from "@/lib/chart-option";
import type { Chart, ChartConfig, ChartData } from "@dataanalix/shared-types";

import { buttonClass } from "./button";
import { Card } from "./card";
import { ChartView } from "./chart-view";
import { EmptyState, ErrorState, Skeleton } from "./states";

const POLL_MS = 1500;
const PERIODS: Period[] = ["day", "week", "month", "quarter", "year"];
const control =
  "min-h-10 w-full min-w-0 rounded-lg border border-field bg-surface px-3 py-2 text-sm font-normal text-ink";

type Sheet = { names: string[]; columns: Column[] };
type Drawn = { config: ChartConfig; answer: ChartData };

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex min-w-0 flex-col gap-1 text-sm font-medium">
      {label}
      {children}
    </label>
  );
}

/** Asks again while the file is still being read. */
async function patiently<T extends { status: string }>(
  request: () => Promise<Response>,
  signal: AbortSignal,
): Promise<T | ErrorKey> {
  for (;;) {
    const response = await request();
    const body = await response.json();
    if (!response.ok) return apiErrorKey(String(body?.error?.code ?? ""));
    if (body.status !== "preparing") return body as T;
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    signal.throwIfAborted();
  }
}

export function ChartBuilder({ datasetId, chart }: { datasetId: string; chart?: Chart }) {
  const t = useTranslations("charts");
  const errors = useTranslations("errors");
  const format = useFormatter();
  const locale = useLocale();
  const router = useRouter();

  const [sheetNumber, setSheetNumber] = useState(chart?.config.sheet ?? 0);
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [drawn, setDrawn] = useState<Drawn | null>(null);
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState(chart?.name ?? "");
  const [saved, setSaved] = useState(false);
  const running = useRef<AbortController | null>(null);
  const results = useRef<HTMLDivElement>(null);
  /** Set when the reader asked for the chart, which on a phone is off screen. */
  const reveal = useRef(false);

  async function show(config: ChartConfig) {
    running.current?.abort();
    const stop = (running.current = new AbortController());
    setBusy(true);
    setFailure(null);
    setSaved(false);
    try {
      const answer = await patiently<ChartData>(
        () =>
          fetch(`/api/datasets/${datasetId}/charts/data`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ config }),
            signal: stop.signal,
          }),
        stop.signal,
      );
      if (stop.signal.aborted) return;
      if (typeof answer === "string") setFailure(answer);
      else setDrawn({ config, answer });
    } catch {
      if (!stop.signal.aborted) setFailure("unavailable");
    }
    if (!stop.signal.aborted) setBusy(false);
  }

  // The columns and their types come from the same reading of the file the preview uses.
  useEffect(() => {
    const stop = new AbortController();
    async function load() {
      try {
        const body = await patiently<{
          status: string;
          sheets: string[];
          columns: Column[];
          amount: number | null;
          error_code?: string;
        }>(
          () =>
            fetch(`/api/datasets/${datasetId}/preview?limit=1&sheet=${sheetNumber}`, {
              signal: stop.signal,
            }),
          stop.signal,
        );
        if (typeof body === "string") return setFailure(body);
        if (body.status === "failed") return setFailure(apiErrorKey(String(body.error_code)));
        setSheet({ names: body.sheets, columns: body.columns });
        // A saved chart opens as it was, drawn from the file as it is.
        if (chart && (chart.config.sheet ?? 0) === sheetNumber) {
          setSettings(fromConfig(chart.config, body.columns));
          void show(chart.config);
        } else setSettings(initial(body.columns, sheetNumber, body.amount));
      } catch {
        if (!stop.signal.aborted) setFailure("unavailable");
      }
    }
    load();
    return () => stop.abort();
    // `chart` only seeds the form; saving refreshes it and must not undo later edits.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [datasetId, sheetNumber]);

  useEffect(() => () => running.current?.abort(), []);

  useEffect(() => {
    if (!drawn || !reveal.current) return;
    reveal.current = false;
    results.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [drawn]);

  const columns = sheet?.columns;
  const config = settings && columns ? toConfig(settings, columns) : null;
  const stale = !!drawn && JSON.stringify(config) !== JSON.stringify(drawn.config);

  const columnName = (index: number) =>
    columns?.[index]?.name || t("columnNumber", { number: index + 1 });

  const drawing = useMemo(() => {
    if (!drawn || drawn.answer.status !== "succeeded" || !columns) return null;
    const c = drawn.config;
    const measure = "y" in c && typeof c.y === "object" ? c.y : null;
    const words: Words = {
      column: columnName,
      measure:
        !measure || measure.fn === "count"
          ? t("rowCount")
          : t("measureOf", {
              type: t(`fn.${measure.fn as Fn}`),
              column: columnName(measure.column!),
            }),
      empty: t("emptyValue"),
      other: t("other"),
      rows: t("rowCount"),
      min: t("min"),
      q1: t("q1"),
      median: t("median"),
      q3: t("q3"),
      max: t("max"),
      outliers: t("outliers"),
      format: (value) => format.number(value, { maximumFractionDigits: 2 }),
    };
    return draw(c, drawn.answer.data, words);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [drawn, columns, locale]);

  if (failure && !sheet) {
    return <ErrorState message={errors(failure)} />;
  }
  if (!sheet || !settings || !columns) return <Skeleton className="h-96" />;
  if (!columns.length) {
    return <EmptyState icon="chart" title={t("noColumnsTitle")} body={t("noColumns")} />;
  }

  const set = (changes: Partial<Settings>) => {
    setSettings(reconcile({ ...settings, ...changes }, columns));
    setSaved(false);
  };
  const options = choices(settings, columns);
  const type = settings.type;
  const dateAxis = isSeries(type) && settings.x !== null && isDate(columns[settings.x]);

  const columnSelect = (
    label: string,
    value: number | null,
    allowed: number[],
    change: (value: number | null) => void,
    none?: string,
  ) => (
    <Field label={label}>
      <select
        className={control}
        value={value ?? ""}
        onChange={(e) => change(e.target.value === "" ? null : Number(e.target.value))}
      >
        {none !== undefined && <option value="">{none}</option>}
        {allowed.map((index) => (
          <option key={index} value={index}>
            {columnName(index)}
          </option>
        ))}
      </select>
    </Field>
  );

  async function store(method: "POST" | "PATCH") {
    if (!drawn || stale) return;
    setBusy(true);
    setFailure(null);
    try {
      const response = await fetch(
        method === "PATCH" ? `/api/charts/${chart!.id}` : `/api/datasets/${datasetId}/charts`,
        {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: name.trim(), config: drawn.config }),
        },
      );
      const body = await response.json();
      if (!response.ok) setFailure(apiErrorKey(String(body?.error?.code ?? "")));
      else if (method === "POST") router.push(`/charts/${body.id}`);
      else {
        setSaved(true);
        router.refresh();
      }
    } catch {
      setFailure("unavailable");
    }
    setBusy(false);
  }

  const answer = drawn?.answer;
  return (
    <div className="grid min-w-0 items-start gap-6 lg:grid-cols-[20rem_minmax(0,1fr)]">
      <Card className="flex flex-col gap-4">
        {sheet.names.length > 1 && (
          <Field label={t("sheet")}>
            <select
              className={control}
              value={sheetNumber}
              onChange={(e) => {
                setSheet(null);
                setDrawn(null);
                setSheetNumber(Number(e.target.value));
              }}
            >
              {sheet.names.map((sheetName, at) => (
                <option key={at} value={at}>
                  {sheetName}
                </option>
              ))}
            </select>
          </Field>
        )}
        <fieldset>
          <legend className="mb-2 text-sm font-medium">{t("type")}</legend>
          <div className="grid grid-cols-3 gap-2">
            {TYPES.map((value) => (
              <button
                key={value}
                type="button"
                aria-pressed={type === value}
                disabled={!possible(value, columns)}
                title={possible(value, columns) ? undefined : t("typeUnavailable")}
                onClick={() => set({ type: value })}
                className="min-h-11 rounded-lg border border-line px-1 py-1 text-xs font-medium hover:bg-canvas disabled:cursor-not-allowed disabled:opacity-40 aria-pressed:border-brand-600 aria-pressed:bg-brand-50 aria-pressed:text-brand-700"
              >
                {t(`types.${value}`)}
              </button>
            ))}
          </div>
          <p className="mt-2 text-xs text-muted">{t(`hints.${type}`)}</p>
        </fieldset>

        {type === "heatmap" ? (
          <>
            <fieldset>
              <legend className="mb-1 text-sm font-medium">{t("numberColumns")}</legend>
              <div className="flex max-h-48 flex-col gap-1 overflow-y-auto">
                {options.numbers.map((index) => (
                  <label key={index} className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={settings.columns.includes(index)}
                      disabled={
                        !settings.columns.includes(index) && settings.columns.length >= 12
                      }
                      onChange={(e) =>
                        setSettings({
                          ...settings,
                          columns: e.target.checked
                            ? [...settings.columns, index]
                            : settings.columns.filter((i) => i !== index),
                        })
                      }
                    />
                    <span className="truncate">{columnName(index)}</span>
                  </label>
                ))}
              </div>
            </fieldset>
            <Field label={t("method")}>
              <select
                className={control}
                value={settings.method}
                onChange={(e) => set({ method: e.target.value as Settings["method"] })}
              >
                <option value="pearson">{t("pearson")}</option>
                <option value="spearman">{t("spearman")}</option>
              </select>
            </Field>
          </>
        ) : type === "box" ? (
          <>
            {columnSelect(t("values"), settings.y, options.y, (y) => set({ y }))}
            {columnSelect(t("groupBy"), settings.x, options.x, (x) => set({ x }), t("noGroups"))}
          </>
        ) : (
          <>
            {columnSelect(t("xAxis"), settings.x, options.x, (x) => set({ x }))}
            {type === "scatter" &&
              columnSelect(t("yAxis"), settings.y, options.y, (y) => set({ y }))}
            {isSeries(type) && (
              <>
                {dateAxis && (
                  <Field label={t("period")}>
                    <select
                      className={control}
                      value={settings.period}
                      onChange={(e) => set({ period: e.target.value as Period })}
                    >
                      {PERIODS.map((value) => (
                        <option key={value} value={value}>
                          {t(`periods.${value}`)}
                        </option>
                      ))}
                    </select>
                  </Field>
                )}
                <Field label={t("measure")}>
                  <select
                    className={control}
                    value={settings.fn}
                    onChange={(e) => set({ fn: e.target.value as Fn })}
                  >
                    {options.fns.map((value) => (
                      <option key={value} value={value}>
                        {t(`fn.${value}`)}
                      </option>
                    ))}
                  </select>
                </Field>
                {settings.fn !== "count" &&
                  columnSelect(t("values"), settings.y, options.y, (y) => set({ y }))}
              </>
            )}
            {type === "histogram" && (
              <Field label={t("bins")}>
                <select
                  className={control}
                  value={settings.bins ?? ""}
                  onChange={(e) => set({ bins: e.target.value ? Number(e.target.value) : null })}
                >
                  <option value="">{t("automatic")}</option>
                  {[5, 10, 20, 30, 50].map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </select>
              </Field>
            )}
            {(type === "scatter" || (isSeries(type) && !isShare(type))) &&
              columnSelect(
                t("splitBy"),
                settings.split,
                options.split,
                (split) => set({ split }),
                type === "stacked" ? undefined : t("noSplit"),
              )}
            {(type === "bar" || type === "hbar" || type === "stacked") && !dateAxis && (
              <Field label={t("order")}>
                <select
                  className={control}
                  value={settings.order}
                  onChange={(e) => set({ order: e.target.value as Settings["order"] })}
                >
                  <option value="value">{t("orderValue")}</option>
                  <option value="category">{t("orderCategory")}</option>
                </select>
              </Field>
            )}
            {(isShare(type) || (isSeries(type) && !isLine(type) && !dateAxis)) && (
              <Field label={t(isShare(type) ? "slices" : "categories")}>
                <select
                  className={control}
                  value={settings.limit}
                  onChange={(e) => set({ limit: Number(e.target.value) })}
                >
                  {(isShare(type) ? [3, 5, 6, 7] : [5, 10, 20, 50]).map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </select>
              </Field>
            )}
          </>
        )}

        <fieldset className="flex flex-col gap-2">
          <legend className="mb-1 text-sm font-medium">{t("filters")}</legend>
          {settings.filters.map((row, at) => {
            const change = (changes: object) =>
              set({
                filters: settings.filters.map((f, i) => (i === at ? { ...f, ...changes } : f)),
              });
            return (
              <div key={at} className="flex flex-col gap-2 rounded-lg border border-line p-2">
                <select
                  className={control}
                  aria-label={t("filterColumn")}
                  value={row.column}
                  onChange={(e) => change({ column: Number(e.target.value) })}
                >
                  {columns.map((_, index) => (
                    <option key={index} value={index}>
                      {columnName(index)}
                    </option>
                  ))}
                </select>
                <select
                  className={control}
                  aria-label={t("filterCondition")}
                  value={row.op}
                  onChange={(e) => change({ op: e.target.value as FilterOp })}
                >
                  {FILTER_OPS.map((op) => (
                    <option key={op} value={op}>
                      {t(`ops.${op}`)}
                    </option>
                  ))}
                </select>
                {row.op !== "is_missing" && row.op !== "not_missing" && (
                  <input
                    className={control}
                    aria-label={t("filterValue")}
                    placeholder={row.op === "in" ? t("listPlaceholder") : t("filterValue")}
                    maxLength={500}
                    value={row.value}
                    onChange={(e) => change({ value: e.target.value })}
                  />
                )}
                {row.op === "between" && (
                  <input
                    className={control}
                    aria-label={t("filterTo")}
                    placeholder={t("filterTo")}
                    maxLength={500}
                    value={row.to}
                    onChange={(e) => change({ to: e.target.value })}
                  />
                )}
                <button
                  type="button"
                  className={buttonClass("ghost", "!min-h-8 self-end !py-1")}
                  onClick={() => set({ filters: settings.filters.filter((_, i) => i !== at) })}
                >
                  {t("removeFilter")}
                </button>
              </div>
            );
          })}
          {settings.filters.length < 10 && (
            <button
              type="button"
              className={buttonClass("secondary", "!min-h-9 !py-1")}
              onClick={() =>
                set({ filters: [...settings.filters, { column: 0, op: "eq", value: "", to: "" }] })
              }
            >
              {t("addFilter")}
            </button>
          )}
        </fieldset>

        <details className="flex flex-col gap-3">
          <summary className="text-sm font-medium">{t("appearance")}</summary>
          <div className="mt-3 flex flex-col gap-3">
            <Field label={t("chartTitle")}>
              <input
                className={control}
                maxLength={120}
                value={settings.title}
                onChange={(e) => set({ title: e.target.value })}
              />
            </Field>
            <Field label={t("xLabel")}>
              <input
                className={control}
                maxLength={80}
                value={settings.xLabel}
                onChange={(e) => set({ xLabel: e.target.value })}
              />
            </Field>
            <Field label={t("yLabel")}>
              <input
                className={control}
                maxLength={80}
                value={settings.yLabel}
                onChange={(e) => set({ yLabel: e.target.value })}
              />
            </Field>
            {(["legend", "dataLabels"] as const).map((key) => (
              <label key={key} className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={settings[key]}
                  onChange={(e) => set({ [key]: e.target.checked })}
                />
                {t(key)}
              </label>
            ))}
          </div>
        </details>

        <button
          type="button"
          className={buttonClass("primary")}
          disabled={!config || busy}
          onClick={() => {
            if (!config) return;
            reveal.current = true;
            void show(config);
          }}
        >
          {busy ? t("working") : t("show")}
        </button>
        {!config && <p className="text-xs text-muted">{t("incomplete")}</p>}
      </Card>

      {/* A saved chart is what was asked for: on a phone it comes before its settings. */}
      <div
        ref={results}
        className={`flex min-w-0 flex-col gap-4 ${chart ? "order-first lg:order-none" : ""}`}
      >
        {failure && <ErrorState message={errors(failure)} />}
        {answer?.status === "failed" && (
          <ErrorState
            message={
              answer.error_column != null
                ? t("errorInColumn", {
                    column: columnName(answer.error_column),
                    message: errors(apiErrorKey(String(answer.error_code))),
                  })
                : errors(apiErrorKey(String(answer.error_code)))
            }
          />
        )}
        {stale && (
          <p role="status" className="text-sm text-muted">
            {t("stale")}
          </p>
        )}
        {busy && !drawing && <Skeleton className="h-96" />}
        {!busy && !drawn && !failure && (
          <EmptyState icon="chart" title={t("emptyTitle")} body={t("emptyBody")} />
        )}
        {drawing && answer && (
          <Card className="flex min-w-0 flex-col gap-3">
            {drawing.empty ? (
              <EmptyState icon="chart" title={t("noDataTitle")} body={t("noData")} />
            ) : (
              <ChartView drawing={drawing} name={drawn.config.title || name || t("untitled")} />
            )}
            <p className="text-xs text-muted">
              {t("rowsUsed", { rows: answer.rows_used ?? 0, total: answer.rows_total ?? 0 })}
              {drawn.config.type === "box" && ` ${t("whiskers")}`}
            </p>
            {!!answer.warnings?.length && (
              <ul className="flex flex-col gap-1 text-sm text-muted">
                {answer.warnings.map((warning, at) => (
                  <li key={at}>
                    {t.has(`warnings.${warning.code}` as "warnings.missing_excluded")
                      ? t(`warnings.${warning.code}` as "warnings.missing_excluded", {
                          column: warning.column == null ? "" : columnName(warning.column),
                          count: warning.count ?? 0,
                        })
                      : warning.code}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}

        {drawn?.answer.status === "succeeded" && (
          <Card>
            <form
              className="flex flex-wrap items-end gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                store(chart ? "PATCH" : "POST");
              }}
            >
              <div className="min-w-48 flex-1">
                <Field label={t("name")}>
                  <input
                    className={control}
                    required
                    maxLength={120}
                    value={name}
                    onChange={(e) => {
                      setName(e.target.value);
                      setSaved(false);
                    }}
                  />
                </Field>
              </div>
              <button
                type="submit"
                className={buttonClass("primary")}
                disabled={busy || stale || !name.trim()}
              >
                {chart ? t("saveChanges") : t("save")}
              </button>
              {chart && (
                <button
                  type="button"
                  className={buttonClass("secondary")}
                  disabled={busy || stale || !name.trim()}
                  onClick={() => store("POST")}
                >
                  {t("saveCopy")}
                </button>
              )}
            </form>
            {saved && (
              <p role="status" className="mt-2 text-sm text-brand-700">
                {t("saved")}
              </p>
            )}
          </Card>
        )}
      </div>
    </div>
  );
}
