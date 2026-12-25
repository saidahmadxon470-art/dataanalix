"use client";

import { useRouter } from "next/navigation";
import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useState, type ReactNode } from "react";

import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import type {
  CleaningPreview,
  CleaningStep,
  DataProfile,
} from "@dataanalix/shared-types";

import { buttonClass } from "./button";
import { Card, Section } from "./card";
import { Dialog } from "./dialog";
import { Skeleton } from "./states";

type Sheet = NonNullable<DataProfile["sheets"]>[number];
type Column = Sheet["columns"][number];
type Summary = NonNullable<CleaningPreview["summary"]>;
type Op = CleaningStep["op"];

/** "before → after": the arrow reads the same in every language. */
const change = (before: string, after: string) => `${before} → ${after}`;

/** A cell's text, with the spaces at its ends made visible: trimming them must show. */
function Cell({ text }: { text: string }) {
  const [, lead, core, trail] = /^(\s*)([\s\S]*?)(\s*)$/.exec(text) ?? ["", "", text, ""];
  const mark = (spaces: string) =>
    spaces && (
      <span className="rounded bg-amber-200 text-amber-900">{"·".repeat(spaces.length)}</span>
    );
  return (
    <span className="whitespace-pre-wrap">
      {mark(lead)}
      {core}
      {mark(trail)}
    </span>
  );
}

const OPS: Op[] = [
  "trim",
  "blank_placeholders",
  "case",
  "convert",
  "fill",
  "drop_missing",
  "drop_duplicates",
];
const POLL_MS = 1500;
const control =
  "min-h-10 rounded-lg border border-field bg-surface px-3 py-2 text-sm font-normal text-ink";
const cell = "px-3 py-1.5 align-top";

/** A column's likely type once the listed steps have run. The API checks it for real. */
function typeAfter(column: Column, index: number, steps: CleaningStep[]) {
  let type: string = column.type;
  for (const step of steps) {
    if (step.op === "convert" && step.column === index && step.invalid !== "keep") type = step.to;
    // Without its stand-ins (N/A, -) a column of numbers is numbers again.
    const emptied =
      step.op === "blank_placeholders" && (!step.columns?.length || step.columns.includes(index));
    if (emptied && column.read_as) type = column.read_as;
  }
  return type;
}

/**
 * Steps the profile's findings call for. Only ones with a single sensible answer: which
 * capitals to use, or what to do with an impossible date, is the user's choice to make. Equal
 * rows are only sure to be copies when something like a receipt number tells records apart.
 */
function suggestionsFor(sheet: Sheet) {
  const found = (code: string) => {
    const columns: number[] = [];
    let count = 0;
    sheet.columns.forEach((column, i) => {
      const finding = column.findings.find((item) => item.code === code);
      if (finding) {
        columns.push(i);
        count += finding.count;
      }
    });
    return { columns, count };
  };
  const spaces = found("surrounding_space");
  const standIns = found("placeholder");
  const list: { step: CleaningStep; count: number }[] = [];
  if (spaces.count) {
    list.push({
      step: { op: "trim", columns: spaces.columns, collapse_spaces: false },
      count: spaces.count,
    });
  }
  if (standIns.count) {
    list.push({
      step: { op: "blank_placeholders", columns: standIns.columns },
      count: standIns.count,
    });
  }
  if (sheet.duplicate_rows && sheet.key_column !== null) {
    list.push({ step: { op: "drop_duplicates" }, count: sheet.duplicate_rows });
  }
  return list;
}

/** The sheet without a column that was calculated: that one is not in the file to be cleaned. */
const own = (sheet: Sheet): Sheet => ({
  ...sheet,
  columns: sheet.columns.filter((_, index) => index !== sheet.made),
});

export function CleaningWorkspace({
  datasetId,
  datasetName,
}: {
  datasetId: string;
  datasetName: string;
}) {
  const t = useTranslations("cleaning");
  const errors = useTranslations("errors");
  const [sheets, setSheets] = useState<Sheet[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const response = await fetch(`/api/datasets/${datasetId}/profile`, {
          signal: stop.signal,
        });
        const body = await response.json();
        if (!response.ok) setFailure(apiErrorKey(String(body?.error?.code ?? "")));
        else if (body.status === "preparing") timer = setTimeout(load, POLL_MS);
        else if (body.status === "failed") setFailure(apiErrorKey(String(body.error_code)));
        else setSheets(body.sheets.map(own));
      } catch {
        if (!stop.signal.aborted) setFailure("unavailable");
      }
    }
    load();
    return () => {
      stop.abort();
      clearTimeout(timer);
    };
  }, [datasetId, attempt]);

  if (failure) {
    return (
      <Card className="flex flex-wrap items-center gap-3">
        <p role="alert" className="flex-1 text-sm text-red-700">
          {errors(failure, { max: "" })}
        </p>
        <button
          type="button"
          className={buttonClass("secondary")}
          onClick={() => {
            setFailure(null);
            setAttempt((value) => value + 1);
          }}
        >
          {t("retry")}
        </button>
      </Card>
    );
  }
  if (!sheets) {
    return (
      <Card className="flex flex-col gap-3">
        <p role="status" className="text-sm text-muted">
          {t("reading")}
        </p>
        <Skeleton className="h-40 w-full" />
      </Card>
    );
  }
  return <Editor datasetId={datasetId} datasetName={datasetName} sheets={sheets} />;
}

function Editor({
  datasetId,
  datasetName,
  sheets,
}: {
  datasetId: string;
  datasetName: string;
  sheets: Sheet[];
}) {
  const t = useTranslations("cleaning");
  const types = useTranslations("preview");
  const errors = useTranslations("errors");
  const format = useFormatter();
  const router = useRouter();
  const [sheet, setSheet] = useState(0);
  const [steps, setSteps] = useState<CleaningStep[]>([]);
  const [preview, setPreview] = useState<CleaningPreview | null>(null);
  const [busy, setBusy] = useState<"preview" | "apply" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState(t("defaultName", { name: datasetName }).slice(0, 120));

  const current = sheets[sheet];
  const columns = current?.columns ?? [];
  const title = (index: number) =>
    columns[index]?.name || types("unnamed", { number: index + 1 });
  const number = (value: number) => format.number(value);

  /** Anything shown in a preview is only true for the steps it was made from. */
  function edit(next: CleaningStep[]) {
    setSteps(next);
    setPreview(null);
    setError(null);
  }

  async function send(path: string, body: object) {
    const response = await fetch(`/api/datasets/${datasetId}/cleaning${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const result = await response.json();
    if (!response.ok) throw apiErrorKey(String(result?.error?.code ?? ""));
    return result;
  }

  const reason = (thrown: unknown) =>
    errors(typeof thrown === "string" ? (thrown as ErrorKey) : "unavailable", { max: "" });

  async function runPreview() {
    setBusy("preview");
    setError(null);
    setPreview(null);
    try {
      let result: CleaningPreview = await send("/preview", { sheet, steps });
      while (result.status === "preparing") {
        await new Promise((resolve) => setTimeout(resolve, POLL_MS));
        result = await send("/preview", { sheet, steps });
      }
      if (result.status === "failed") {
        const message = reason(apiErrorKey(String(result.error_code)));
        setError(
          result.failed_step === null || result.failed_step === undefined
            ? message
            : t("stepFailed", { number: result.failed_step + 1, message }),
        );
      } else setPreview(result);
    } catch (thrown) {
      setError(reason(thrown));
    } finally {
      setBusy(null);
    }
  }

  async function apply() {
    if (!preview?.token) return;
    setBusy("apply");
    setError(null);
    try {
      const result = await send("", { sheet, steps, token: preview.token, name: name.trim() });
      router.push(`/datasets/${result.dataset.id}`);
      router.refresh();
    } catch (thrown) {
      setError(reason(thrown));
      setBusy(null);
    }
  }

  const describe = (step: CleaningStep): string => {
    const list = (chosen: number[] | undefined) =>
      chosen?.length ? chosen.map(title).join(", ") : t("allColumns");
    switch (step.op) {
      case "trim":
        return t("describe.trim", {
          columns: list(step.columns),
          collapse: step.collapse_spaces ? "yes" : "no",
        });
      case "case":
        return t("describe.case", { columns: list(step.columns), mode: t(`modes.${step.mode}`) });
      case "blank_placeholders":
        return t("describe.blank_placeholders", { columns: list(step.columns) });
      case "convert":
        return t("describe.convert", {
          column: title(step.column),
          type: types(`types.${step.to}`),
          invalid: t(`invalid.${step.invalid}`),
        });
      case "fill":
        return step.method === "value"
          ? t("describe.fillValue", { column: title(step.column), value: step.value ?? "" })
          : t("describe.fill", { column: title(step.column), method: t(`methods.${step.method}`) });
      case "drop_missing":
        return t("describe.drop_missing", { columns: list(step.columns) });
      case "drop_duplicates":
        return t("describe.drop_duplicates");
    }
  };

  // Offered until a step of that kind is in the list.
  const suggested = current
    ? suggestionsFor(current).filter(({ step }) => !steps.some((added) => added.op === step.op))
    : [];

  return (
    <>
      <Section
        title={t("columnsTitle")}
        action={
          sheets.length > 1 && (
            <label className="flex items-center gap-2 text-sm">
              {t("sheet")}
              <select
                value={sheet}
                disabled={busy !== null}
                onChange={(event) => {
                  setSheet(Number(event.target.value));
                  edit([]);
                }}
                className={control}
              >
                {sheets.map((option, i) => (
                  <option key={option.name} value={i}>
                    {option.name}
                  </option>
                ))}
              </select>
            </label>
          )
        }
      >
        <Card className="flex flex-col gap-2 !p-0">
          <p className="px-3 pt-3 text-sm text-muted">
            {t("overview", {
              rows: current?.rows ?? 0,
              duplicates: current?.duplicate_rows ?? 0,
            })}
          </p>
          <div tabIndex={0} role="region" aria-label={t("columnsTitle")} className="max-h-72 overflow-auto">
            <table className="w-full min-w-[32rem] text-left text-sm">
              <thead className="bg-canvas text-xs text-muted">
                <tr>
                  {(["column", "type", "missing", "notes"] as const).map((label) => (
                    <th key={label} scope="col" className="px-3 py-2 font-semibold">
                      {t(label)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {columns.map((column, i) => (
                  <tr key={i} className="border-t border-line">
                    <th scope="row" className={`${cell} font-medium break-words`}>
                      {title(i)}
                    </th>
                    <td className={cell}>{types(`types.${column.type}`)}</td>
                    <td className={`${cell} tabular-nums`}>{number(column.missing)}</td>
                    <td className={`${cell} text-muted`}>
                      {column.findings
                        .filter((finding) => !["high_missing", "all_missing"].includes(finding.code))
                        .map((finding) =>
                          t(`finding.${finding.code}`, { count: finding.count }),
                        )
                        .join(" · ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </Section>

      {columns.length === 0 ? (
        <Card>
          <p className="text-center text-sm text-muted">{t("emptySheet")}</p>
        </Card>
      ) : (
        <Section title={t("stepsTitle")}>
          <Card className="flex flex-col gap-4">
            <p className="text-sm text-muted">{t("stepsNote")}</p>
            {suggested.length > 0 && (
              <div className="flex flex-col gap-2 rounded-lg border border-line p-3 text-sm">
                <h3 className="font-semibold">{t("suggested")}</h3>
                <ul className="flex flex-col gap-2">
                  {suggested.map(({ step, count }) => (
                    <li key={step.op} className="flex flex-wrap items-center gap-3">
                      <span className="min-w-0 flex-1 break-words">
                        {describe(step)}
                        <span className="block text-xs text-muted">
                          {t(`suggestionWhy.${step.op as "trim"}`, { count })}
                        </span>
                      </span>
                      <button
                        type="button"
                        disabled={busy !== null || steps.length >= 20}
                        aria-label={t("addSuggested", { step: describe(step) })}
                        className={buttonClass("secondary")}
                        onClick={() => edit([...steps, step])}
                      >
                        {t("addStep")}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <StepForm
              key={sheet}
              columns={columns}
              steps={steps}
              title={title}
              disabled={busy !== null || steps.length >= 20}
              onAdd={(step) => edit([...steps, step])}
            />
            {steps.length > 0 && (
              <ol className="flex flex-col divide-y divide-line rounded-lg border border-line text-sm">
                {steps.map((step, i) => (
                  <li key={i} className="flex items-center gap-3 px-3 py-2">
                    <span className="text-muted tabular-nums">{i + 1}</span>
                    <span className="min-w-0 flex-1 break-words">{describe(step)}</span>
                    <button
                      type="button"
                      disabled={busy !== null}
                      aria-label={t("removeStepNumber", { number: i + 1 })}
                      className={buttonClass("ghost")}
                      onClick={() => edit(steps.filter((_, at) => at !== i))}
                    >
                      {t("removeStep")}
                    </button>
                  </li>
                ))}
              </ol>
            )}
            <button
              type="button"
              className={buttonClass("primary", "self-start")}
              disabled={steps.length === 0 || busy !== null}
              onClick={runPreview}
            >
              {busy === "preview" ? t("previewing") : t("previewButton")}
            </button>
            {error && (
              <p role="alert" className="text-sm text-red-700">
                {error}
              </p>
            )}
          </Card>
        </Section>
      )}

      {preview?.summary && (
        <Section title={t("impactTitle")}>
          <Impact summary={preview.summary} title={title} describe={steps.map(describe)} />
          <Card className="flex flex-col gap-3">
            <label className="flex flex-col gap-1 text-sm font-medium">
              {t("name")}
              <input
                value={name}
                maxLength={120}
                onChange={(event) => setName(event.target.value)}
                className={control}
              />
            </label>
            <p className="text-sm text-muted">{t("safeNote")}</p>
            {preview.summary.cells_changed + preview.summary.rows_removed === 0 ? (
              <p className="text-sm">{t("nothingChanges")}</p>
            ) : preview.summary.rows_after === 0 ? (
              <p className="text-sm">{errors("cleanEmptyResult")}</p>
            ) : (
              <div className="self-start">
                <Dialog label={t("apply")} title={t("confirmTitle")} closeLabel={t("close")}>
                  <p className="mb-4 text-sm">
                    {t("confirmBody", {
                      cells: preview.summary.cells_changed,
                      rows: preview.summary.rows_removed,
                    })}
                  </p>
                  <button
                    type="button"
                    className={buttonClass("primary")}
                    disabled={busy !== null || !name.trim()}
                    onClick={apply}
                  >
                    {busy === "apply" ? t("applying") : t("confirm")}
                  </button>
                  {error && (
                    <p role="alert" className="mt-3 text-sm text-red-700">
                      {error}
                    </p>
                  )}
                </Dialog>
              </div>
            )}
          </Card>
        </Section>
      )}
    </>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-sm font-medium">
      {label}
      {children}
    </label>
  );
}

function StepForm({
  columns,
  steps,
  title,
  disabled,
  onAdd,
}: {
  columns: Column[];
  steps: CleaningStep[];
  title: (index: number) => string;
  disabled: boolean;
  onAdd: (step: CleaningStep) => void;
}) {
  const t = useTranslations("cleaning");
  const types = useTranslations("preview");
  const [op, setOp] = useState<Op>("trim");
  const [chosen, setChosen] = useState<number[]>([]);
  const [column, setColumn] = useState(0);
  const [collapse, setCollapse] = useState(false);
  const [mode, setMode] = useState<"lower" | "upper" | "title">("title");
  const [to, setTo] = useState<"integer" | "decimal" | "date" | "boolean">("integer");
  const [invalid, setInvalid] = useState<"keep" | "empty" | "drop">("keep");
  const [method, setMethod] = useState<"mean" | "median" | "value">("value");
  const [value, setValue] = useState("");

  const kind = typeAfter(columns[column], column, steps);
  const numeric = kind === "integer" || kind === "decimal";
  const how = numeric ? method : "value";
  // Which columns a multi-column step can be given.
  const offered = columns
    .map((_, i) => i)
    .filter((i) => op !== "case" || typeAfter(columns[i], i, steps) === "text");
  const picked = chosen.filter((i) => offered.includes(i));
  const several = op === "trim" || op === "case" || op === "blank_placeholders" || op === "drop_missing";
  const single = op === "convert" || op === "fill";
  const ready =
    !(op === "case" || op === "drop_missing" ? picked.length === 0 : false) &&
    !(op === "fill" && how === "value" && !value.trim());

  function build(): CleaningStep {
    switch (op) {
      case "trim":
        return { op, columns: picked, collapse_spaces: collapse };
      case "case":
        return { op, columns: picked, mode };
      case "blank_placeholders":
        return { op, columns: picked };
      case "convert":
        return { op, column, to, invalid };
      case "fill":
        return { op, column, method: how, value: how === "value" ? value : null };
      case "drop_missing":
        return { op, columns: picked };
      case "drop_duplicates":
        return { op };
    }
  }

  return (
    <div className="flex flex-col gap-3 rounded-lg bg-canvas p-3">
      <div className="flex flex-wrap items-end gap-3">
        <Field label={t("operation")}>
          <select
            value={op}
            onChange={(event) => {
              setOp(event.target.value as Op);
              setChosen([]);
            }}
            className={control}
          >
            {OPS.map((option) => (
              <option key={option} value={option}>
                {t(`ops.${option}`)}
              </option>
            ))}
          </select>
        </Field>
        {single && (
          <Field label={t("column")}>
            <select
              value={column}
              onChange={(event) => setColumn(Number(event.target.value))}
              className={`${control} max-w-64`}
            >
              {columns.map((_, i) => (
                <option key={i} value={i}>
                  {title(i)}
                </option>
              ))}
            </select>
          </Field>
        )}
        {op === "case" && (
          <Field label={t("mode")}>
            <select
              value={mode}
              onChange={(event) => setMode(event.target.value as typeof mode)}
              className={control}
            >
              {(["title", "lower", "upper"] as const).map((option) => (
                <option key={option} value={option}>
                  {t(`modes.${option}`)}
                </option>
              ))}
            </select>
          </Field>
        )}
        {op === "convert" && (
          <>
            <Field label={t("target")}>
              <select
                value={to}
                onChange={(event) => setTo(event.target.value as typeof to)}
                className={control}
              >
                {(["integer", "decimal", "date", "boolean"] as const).map((option) => (
                  <option key={option} value={option}>
                    {types(`types.${option}`)}
                  </option>
                ))}
              </select>
            </Field>
            <Field label={t("invalidLabel")}>
              <select
                value={invalid}
                onChange={(event) => setInvalid(event.target.value as typeof invalid)}
                className={control}
              >
                {(["keep", "empty", "drop"] as const).map((option) => (
                  <option key={option} value={option}>
                    {t(`invalid.${option}`)}
                  </option>
                ))}
              </select>
            </Field>
          </>
        )}
        {op === "fill" && (
          <>
            <Field label={t("method")}>
              <select
                value={how}
                onChange={(event) => setMethod(event.target.value as typeof method)}
                className={control}
              >
                {(numeric ? (["value", "mean", "median"] as const) : (["value"] as const)).map(
                  (option) => (
                    <option key={option} value={option}>
                      {t(`methods.${option}`)}
                    </option>
                  ),
                )}
              </select>
            </Field>
            {how === "value" && (
              <Field label={t("value")}>
                <input
                  value={value}
                  maxLength={200}
                  onChange={(event) => setValue(event.target.value)}
                  className={control}
                />
              </Field>
            )}
          </>
        )}
      </div>

      {several && (
        <fieldset className="text-sm">
          <legend className="mb-1 font-medium">
            {op === "trim" || op === "blank_placeholders" ? t("columnsOptional") : t("columnsChoose")}
          </legend>
          <div className="flex max-h-32 flex-wrap gap-x-4 gap-y-1 overflow-auto">
            {offered.map((i) => (
              <label key={i} className="flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={picked.includes(i)}
                  onChange={(event) =>
                    setChosen(
                      event.target.checked ? [...picked, i] : picked.filter((at) => at !== i),
                    )
                  }
                />
                {title(i)}
              </label>
            ))}
          </div>
        </fieldset>
      )}
      {op === "trim" && (
        <label className="flex items-center gap-1.5 text-sm">
          <input
            type="checkbox"
            checked={collapse}
            onChange={(event) => setCollapse(event.target.checked)}
          />
          {t("collapse")}
        </label>
      )}
      <p className="text-xs text-muted">{t(`help.${op}`)}</p>
      <button
        type="button"
        className={buttonClass("secondary", "self-start")}
        disabled={disabled || !ready}
        onClick={() => {
          onAdd(build());
          setChosen([]);
          setValue("");
        }}
      >
        {t("addStep")}
      </button>
    </div>
  );
}

function Impact({
  summary,
  title,
  describe,
}: {
  summary: Summary;
  title: (index: number) => string;
  describe: string[];
}) {
  const t = useTranslations("cleaning");
  const types = useTranslations("preview");
  const format = useFormatter();
  const number = (value: number) => format.number(value);
  const value = (text: string | null) =>
    text === null ? (
      <span className="text-xs text-muted">{types("null")}</span>
    ) : text === "" ? (
      <span className="text-xs text-muted italic">{types("blank")}</span>
    ) : (
      <Cell text={text} />
    );
  const changed = summary.columns.filter((column) => column.changed > 0);

  return (
    <>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {(
          [
            ["rowsResult", change(number(summary.rows_before), number(summary.rows_after))],
            ["rowsRemoved", number(summary.rows_removed)],
            ["rowsChanged", number(summary.rows_changed)],
            ["cellsChanged", number(summary.cells_changed)],
          ] as const
        ).map(([label, text]) => (
          <Card key={label} className="!p-3">
            <dt className="text-xs text-muted">{t(label)}</dt>
            <dd className="text-lg font-semibold tabular-nums">{text}</dd>
          </Card>
        ))}
      </dl>

      <Card className="flex flex-col gap-3 text-sm">
        <h3 className="font-semibold">{t("byStep")}</h3>
        <ol className="flex flex-col gap-1">
          {summary.steps.map((step, i) => (
            <li key={i} className="break-words">
              {describe[i]}:{" "}
              <span className="text-muted">
                {t("stepResult", { cells: step.cells_changed, rows: step.rows_removed })}
              </span>
            </li>
          ))}
        </ol>
        {summary.warnings.map((warning) => (
          <p key={warning} className="rounded-lg bg-amber-50 px-3 py-2 text-amber-800">
            {t(`warnings.${warning as "becomes_decimal" | "formula_text"}`, {
              count: summary.formula_cells,
            })}
          </p>
        ))}
      </Card>

      {changed.length > 0 && (
        <Card className="overflow-x-auto !p-0">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <caption className="px-3 py-2 text-left font-semibold">{t("byColumn")}</caption>
            <thead className="bg-canvas text-xs text-muted">
              <tr>
                {(["column", "changedCells", "type", "missing"] as const).map((label) => (
                  <th key={label} scope="col" className="px-3 py-2 font-semibold">
                    {t(label)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {changed.map((column) => (
                <tr key={column.index} className="border-t border-line">
                  <th scope="row" className={`${cell} font-medium`}>
                    {title(column.index)}
                  </th>
                  <td className={`${cell} tabular-nums`}>{number(column.changed)}</td>
                  <td className={cell}>
                    {column.type_after === column.type_before
                      ? types(`types.${column.type_before}`)
                      : change(
                          types(`types.${column.type_before}`),
                          types(`types.${column.type_after}`),
                        )}
                  </td>
                  <td className={`${cell} tabular-nums`}>
                    {change(number(column.missing_before), number(column.missing_after))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {summary.changed_examples.length > 0 && (
        <Card className="overflow-x-auto !p-0">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <caption className="px-3 py-2 text-left font-semibold">{t("examples")}</caption>
            <thead className="bg-canvas text-xs text-muted">
              <tr>
                {(["row", "column", "before", "after"] as const).map((label) => (
                  <th key={label} scope="col" className="px-3 py-2 font-semibold">
                    {t(label)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {summary.changed_examples.map((example) => (
                <tr key={`${example.row}-${example.column}`} className="border-t border-line">
                  <td className={`${cell} tabular-nums`}>{example.row}</td>
                  <td className={cell}>{title(example.column)}</td>
                  <td className={`${cell} bg-red-50`}>{value(example.before)}</td>
                  <td className={`${cell} bg-green-50`}>{value(example.after)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {summary.removed_examples.length > 0 && (
        <Card className="overflow-x-auto !p-0">
          <table className="w-full text-left text-sm">
            <caption className="px-3 py-2 text-left font-semibold">{t("removedExamples")}</caption>
            <thead className="bg-canvas text-xs text-muted">
              <tr>
                <th scope="col" className="px-3 py-2 font-semibold">
                  {t("row")}
                </th>
                {summary.columns.map((column) => (
                  <th key={column.index} scope="col" className="px-3 py-2 font-semibold">
                    {title(column.index)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {summary.removed_examples.map((removed) => (
                <tr key={removed.row} className="border-t border-line">
                  <td className={`${cell} tabular-nums`}>{removed.row}</td>
                  {removed.values.map((text, i) => (
                    <td key={i} className={cell}>
                      {value(text)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}
