"use client";

import { useRouter } from "next/navigation";
import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import { NOTHING } from "@/lib/format";
import type {
  CleaningPreview,
  CleaningStep,
  DataProfile,
} from "@dataanalix/shared-types";

import { buttonClass, fieldClass } from "./button";
import { Card } from "./card";
import { Icon } from "./icons";
import { Skeleton } from "./states";
import { Fold } from "./ui";

type Sheet = NonNullable<DataProfile["sheets"]>[number];
type Column = Sheet["columns"][number];
type Summary = NonNullable<CleaningPreview["summary"]>;
type Op = CleaningStep["op"];
type Gap = NonNullable<Summary["gaps"]>[number];
type Fill = Extract<CleaningStep, { op: "fill" }>;

/** A cell's text, with the spaces at its ends made visible: trimming them must show. */
function Cell({ text }: { text: string }) {
  const [, lead, core, trail] = /^(\s*)([\s\S]*?)(\s*)$/.exec(text) ?? ["", "", text, ""];
  const mark = (spaces: string) =>
    spaces && (
      <span className="rounded bg-amber-200 text-amber-900">{SPACE.repeat(spaces.length)}</span>
    );
  return (
    <span className="whitespace-pre-wrap">
      {mark(lead)}
      {core}
      {mark(trail)}
    </span>
  );
}

/** Columns with empty cells that are shown at first. */
const FIRST_GAPS = 5;
/** How a space that must be seen is drawn. */
const SPACE = "·";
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
const MOST_STEPS = 20;
/** One value that is put back can make another one known: the price, and then the sum. */
const ROUNDS = 3;
const METHODS = ["value", "median", "mean", "typical", "frequent", "previous"] as const;
type Method = (typeof METHODS)[number];
const cell = "px-4 py-2.5 align-top sm:px-6";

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
      <Card className="flex max-w-4xl flex-wrap items-center gap-3">
        <p role="alert" className="flex-1 text-red-700">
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
      <Card className="flex max-w-4xl flex-col gap-3">
        <p role="status" className="text-muted">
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
  const router = useRouter();
  const [sheet, setSheet] = useState(0);
  const [steps, setSteps] = useState<CleaningStep[]>([]);
  const [preview, setPreview] = useState<CleaningPreview | null>(null);
  const [busy, setBusy] = useState<"preview" | "save" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState(t("defaultName", { name: datasetName }).slice(0, 120));
  /** The empty cells that are left after the steps, and what the file itself says of them. */
  const [gaps, setGaps] = useState<Gap[]>([]);
  /** Which preview is the newest: an older one that comes back later is not shown. */
  const turn = useRef(0);
  const touched = useRef(false);

  const current = sheets[sheet];
  const columns = current?.columns ?? [];
  const title = (index: number) =>
    columns[index]?.name || types("unnamed", { number: index + 1 });

  /** What is shown is only true for the steps it was made from: it is worked out again at once. */
  function edit(next: CleaningStep[], of = sheet, rounds = 0) {
    turn.current += 1;
    touched.current = true;
    setSteps(next);
    setPreview(null);
    setError(null);
    setBusy(null);
    if (sheets[of]?.columns.length) void look(next, of, rounds);
    else setGaps([]);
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

  /** `rounds`: how many times more what the file itself can tell is put back without asking. */
  async function look(steps: CleaningStep[], sheet: number, rounds = 0) {
    const mine = turn.current;
    const old = () => mine !== turn.current;
    setBusy("preview");
    try {
      let result: CleaningPreview = await send("/preview", { sheet, steps });
      while (result.status === "preparing" && !old()) {
        await new Promise((resolve) => setTimeout(resolve, POLL_MS));
        result = await send("/preview", { sheet, steps });
      }
      if (old()) return;
      const left = result.summary?.gaps ?? [];
      setGaps(left);
      const known = left.flatMap((gap) => (gap.step ? [gap.step] : []));
      if (rounds && known.length && steps.length + known.length <= MOST_STEPS) {
        edit([...steps, ...known], sheet, rounds - 1);
        return;
      }
      // Before anything is chosen the file is only looked at: nothing was asked that could fail.
      if (result.status === "failed" && steps.length) {
        const message = reason(apiErrorKey(String(result.error_code)));
        setError(
          result.failed_step === null || result.failed_step === undefined
            ? message
            : t("stepFailed", { number: result.failed_step + 1, message }),
        );
      } else setPreview(result);
    } catch (thrown) {
      if (!old() && steps.length) setError(reason(thrown));
    }
    if (!old()) setBusy(null);
  }

  // The first look, for the cells that are empty. Later ones follow from what is chosen.
  useEffect(() => {
    void Promise.resolve().then(() => {
      if (!touched.current && columns.length) void look([], 0);
    });
    return () => void (turn.current += 1);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once, when the page opens
  }, []);

  async function save() {
    if (!preview?.token) return;
    setBusy("save");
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

  const describeFill = (step: Fill): string => {
    const column = title(step.column);
    const [first, second] = (step.of ?? []).map(title);
    switch (step.method) {
      case "value":
        return t("describe.fillValue", { column, value: step.value ?? "" });
      case "product":
      case "quotient":
        return t(`describe.${step.method}`, { column, first, second });
      case "same":
      case "typical":
        return t(`describe.${step.method}`, { column, by: first });
      default:
        return t("describe.fill", { column, method: t(`methods.${step.method}`) });
    }
  };

  const describe = (step: CleaningStep): string => {
    const list = (chosen: number[] | undefined) =>
      chosen?.length ? chosen.map(title).join(", ") : t("allColumns");
    switch (step.op) {
      case "trim":
        return t(step.collapse_spaces ? "describe.trimInside" : "describe.trim", {
          columns: list(step.columns),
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
        return describeFill(step);
      case "drop_missing":
        return t("describe.drop_missing", { columns: list(step.columns) });
      case "drop_duplicates":
        return t("describe.drop_duplicates");
    }
  };

  // Offered until a step of that kind is in the list.
  const found = current
    ? suggestionsFor(current).filter(({ step }) => !steps.some((added) => added.op === step.op))
    : [];
  const suggested = [
    ...found.map(({ step, count }) => ({
      step,
      why: t(`suggestionWhy.${step.op as "trim"}`, { count }),
    })),
    ...gaps.flatMap(({ step, restored, column }) =>
      step ? [{ step, why: t("suggestionWhy.known", { count: restored, column: title(column) }) }] : [],
    ),
  ];
  // What nothing in the file tells. That is only sure once N/A and the like are gone: they keep a
  // column of numbers from being read as one, and the sum may tell the price.
  const unsure = found.some(({ step }) => step.op === "blank_placeholders");
  const unknown = unsure ? [] : gaps.filter((gap) => !gap.step);

  const full = steps.length >= MOST_STEPS;
  const summary = steps.length ? preview?.summary : undefined;
  const changes = summary ? summary.cells_changed + summary.rows_removed : 0;
  const alert = error && (
    <p role="alert" className="text-sm text-red-700">
      {error}
    </p>
  );

  return (
    <div className="flex min-w-0 max-w-4xl flex-col gap-5">
      {sheets.length > 1 && (
        <Field label={t("sheet")}>
          <select
            value={sheet}
            disabled={busy === "save"}
            onChange={(event) => {
              const next = Number(event.target.value);
              setSheet(next);
              edit([], next);
            }}
            className={`${fieldClass} max-w-sm`}
          >
            {sheets.map((option, i) => (
              <option key={option.name} value={i}>
                {option.name}
              </option>
            ))}
          </select>
        </Field>
      )}
      {columns.length === 0 ? (
        <Card>
          <p className="text-muted">{t("emptySheet")}</p>
        </Card>
      ) : (
        <Card className="flex flex-col gap-5">
          {suggested.length > 0 ? (
            <div className="flex flex-col gap-4">
              <h2 className="text-lg font-semibold">{t("suggested")}</h2>
              <ul className="flex flex-col gap-3">
                {suggested.map(({ step, why }) => (
                  <li key={JSON.stringify(step)} className="flex flex-wrap items-center gap-x-4 gap-y-2">
                    <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-brand-50 text-brand-700">
                      <Icon name="broom" className="size-5" />
                    </span>
                    <span className="min-w-0 flex-1 basis-52 break-words">
                      <span className="block font-medium">{why}</span>
                      <span className="block text-sm text-muted">{describe(step)}</span>
                    </span>
                    {suggested.length > 1 && (
                      <button
                        type="button"
                        disabled={busy === "save" || full}
                        aria-label={t("addSuggested", { step: describe(step) })}
                        className={buttonClass("secondary")}
                        onClick={() => edit([...steps, step])}
                      >
                        {t("doThis")}
                      </button>
                    )}
                  </li>
                ))}
              </ul>
              <button
                type="button"
                disabled={busy === "save" || steps.length + suggested.length > MOST_STEPS}
                className={buttonClass("primary", "self-start")}
                onClick={() =>
                  // What the file tells is looked for again once N/A and the like are gone.
                  edit([...steps, ...found.map(({ step }) => step)], sheet, ROUNDS)
                }
              >
                {t(suggested.length > 1 ? "doAll" : "doThis")}
              </button>
            </div>
          ) : (
            steps.length === 0 &&
            !unknown.length &&
            !busy && (
              <div>
                <h2 className="text-lg font-semibold">{t("suggestedNone")}</h2>
                <p className="mt-1 text-muted">{t("suggestedNoneBody")}</p>
              </div>
            )
          )}
          {unknown.length > 0 && (
            <Unknown
              gaps={unknown}
              columns={columns}
              steps={steps}
              title={title}
              disabled={busy !== null || full}
              onAdd={(...added) => edit([...steps, ...added].slice(0, MOST_STEPS))}
            />
          )}
          {steps.length > 0 && (
            <div>
              <h2 className="text-lg font-semibold">{t("stepsTitle")}</h2>
              {steps.length > 1 && <p className="text-sm text-muted">{t("stepsNote")}</p>}
              <ol className="mt-2 flex flex-col divide-y divide-line">
                {steps.map((step, i) => (
                  <li key={i} className="flex items-center gap-3 py-1.5">
                    {steps.length > 1 && <span className="figure text-muted">{i + 1}</span>}
                    <span className="min-w-0 flex-1 break-words">{describe(step)}</span>
                    <button
                      type="button"
                      disabled={busy === "save"}
                      aria-label={t("removeStepNumber", { number: i + 1 })}
                      title={t("removeStep")}
                      className="flex size-11 shrink-0 items-center justify-center rounded-full text-muted hover:bg-solid hover:text-ink"
                      onClick={() => edit(steps.filter((_, at) => at !== i))}
                    >
                      <Icon name="close" className="size-5" />
                    </button>
                  </li>
                ))}
              </ol>
            </div>
          )}
          <Fold label={t("yourself")}>
            <StepForm
              key={sheet}
              columns={columns}
              steps={steps}
              title={title}
              disabled={busy === "save" || full}
              onAdd={(step) => edit([...steps, step])}
            />
          </Fold>
          {!summary && alert}
        </Card>
      )}

      {busy === "preview" && (
        <Card className="flex flex-col gap-3">
          <p role="status" className="text-muted">
            {t("previewing")}
          </p>
          <Skeleton className="h-24 w-full" />
        </Card>
      )}

      {summary && (
        <>
          <Impact summary={summary} title={title} describe={steps.map(describe)} />
          {changes > 0 && summary.rows_after > 0 && (
            <Card>
              <form
                className="flex flex-col gap-4 sm:flex-row sm:items-end"
                onSubmit={(event) => {
                  event.preventDefault();
                  void save();
                }}
              >
                <div className="min-w-0 flex-1">
                  <Field label={t("name")}>
                    <input
                      value={name}
                      required
                      maxLength={120}
                      onChange={(event) => setName(event.target.value)}
                      className={fieldClass}
                    />
                  </Field>
                </div>
                <button
                  type="submit"
                  className={buttonClass("primary")}
                  disabled={busy !== null || !name.trim()}
                >
                  {busy === "save" ? t("applying") : t("apply")}
                </button>
              </form>
              {alert && <div className="mt-3">{alert}</div>}
            </Card>
          )}
          {summary.rows_after === 0 && (
            <Card>
              <p>{errors("cleanEmptyResult")}</p>
            </Card>
          )}
        </>
      )}
    </div>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex min-w-0 flex-col gap-1.5 text-sm font-medium">
      {label}
      {children}
    </label>
  );
}

/**
 * Empty cells that nothing in the file explains. Leaving them so is the honest answer: sums and
 * averages go without them. Anything written there is a guess, and the choice is the person's.
 */
function Unknown({
  gaps,
  columns,
  steps,
  title,
  disabled,
  onAdd,
}: {
  gaps: Gap[];
  columns: Column[];
  steps: CleaningStep[];
  title: (index: number) => string;
  disabled: boolean;
  onAdd: (...steps: CleaningStep[]) => void;
}) {
  const t = useTranslations("cleaning");
  const [all, setAll] = useState(false);
  const shown = all ? gaps : gaps.slice(0, FIRST_GAPS);

  function stepFor(column: number, choice: string): CleaningStep {
    if (choice === "drop") return { op: "drop_missing", columns: [column] };
    if (choice === "unknown") {
      return { op: "fill", column, method: "value", value: t("gaps.unknownValue"), of: [] };
    }
    if (choice === "zero") return { op: "fill", column, method: "value", value: "0", of: [] };
    return { op: "fill", column, method: choice as "previous", value: null, of: [] };
  }

  /** Every column the analyst's usual way at once. Rows go first, so that they count in nothing. */
  function fillAll() {
    const drop = gaps.filter((gap) => gap.advised === "drop").map((gap) => gap.column);
    onAdd(
      ...(drop.length ? [{ op: "drop_missing" as const, columns: drop }] : []),
      ...gaps.flatMap(({ column, advised }) =>
        advised && advised !== "drop" ? [stepFor(column, advised)] : [],
      ),
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div>
        <h2 className="text-lg font-semibold">{t("gaps.title")}</h2>
        <p className="mt-1 text-sm text-muted">{t("gaps.note")}</p>
      </div>
      {gaps.some((gap) => gap.advised) && (
        <div className="flex flex-col gap-1.5">
          <button
            type="button"
            disabled={disabled}
            className={buttonClass("primary", "self-start")}
            onClick={fillAll}
          >
            {t("gaps.all")}
          </button>
          <p className="text-sm text-muted">{t("gaps.allNote")}</p>
        </div>
      )}
      <ul className="flex flex-col divide-y divide-line">
        {shown.map(({ column, missing }) => {
          const kind = typeAfter(columns[column], column, steps);
          const numeric = kind === "integer" || kind === "decimal";
          const choices = numeric
            ? (["zero", "median", "mean", "previous", "drop"] as const)
            : kind === "text"
              ? (["unknown", "frequent", "previous", "drop"] as const)
              : (["previous", "drop"] as const);
          return (
            <li key={column} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
              <span className="min-w-0 flex-1 basis-52 break-words">
                {t("gaps.count", { column: title(column), count: missing })}
              </span>
              <select
                value=""
                disabled={disabled}
                aria-label={t("gaps.choose", { column: title(column) })}
                onChange={(event) => event.target.value && onAdd(stepFor(column, event.target.value))}
                className={`${fieldClass} w-full sm:w-72`}
              >
                <option value="">{t("gaps.leave")}</option>
                {choices.map((choice) => (
                  <option key={choice} value={choice}>
                    {t(`gaps.choices.${choice}`)}
                  </option>
                ))}
              </select>
            </li>
          );
        })}
      </ul>
      {shown.length < gaps.length && (
        <button
          type="button"
          className={buttonClass("secondary", "self-start")}
          onClick={() => setAll(true)}
        >
          {t("gaps.showAll", { count: gaps.length })}
        </button>
      )}
    </div>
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
  const [method, setMethod] = useState<Method>("value");
  const [by, setBy] = useState(0);
  const [value, setValue] = useState("");

  const kind = typeAfter(columns[column], column, steps);
  const numeric = kind === "integer" || kind === "decimal";
  const methods = columns.length > 1 ? METHODS : METHODS.filter((option) => option !== "typical");
  const fits = methods.filter((option) => numeric || (option !== "mean" && option !== "median"));
  const how = fits.includes(method) ? method : "value";
  // The column that tells the names apart: never the one that is filled.
  const names = columns.map((_, i) => i).filter((i) => i !== column);
  const named = names.includes(by) ? by : names[0];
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
        return {
          op,
          column,
          method: how,
          value: how === "value" ? value : null,
          of: how === "typical" ? [named] : [],
        };
      case "drop_missing":
        return { op, columns: picked };
      case "drop_duplicates":
        return { op };
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("operation")}>
          <select
            value={op}
            onChange={(event) => {
              setOp(event.target.value as Op);
              setChosen([]);
            }}
            className={fieldClass}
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
              className={fieldClass}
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
              className={fieldClass}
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
                className={fieldClass}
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
                className={fieldClass}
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
                className={fieldClass}
              >
                {fits.map((option) => (
                  <option key={option} value={option}>
                    {t(`methods.${option}`)}
                  </option>
                ))}
              </select>
            </Field>
            {how === "typical" && (
              <Field label={t("byWhich")}>
                <select
                  value={named}
                  onChange={(event) => setBy(Number(event.target.value))}
                  className={fieldClass}
                >
                  {names.map((i) => (
                    <option key={i} value={i}>
                      {title(i)}
                    </option>
                  ))}
                </select>
              </Field>
            )}
            {how === "value" && (
              <Field label={t("value")}>
                <input
                  value={value}
                  maxLength={200}
                  onChange={(event) => setValue(event.target.value)}
                  className={fieldClass}
                />
              </Field>
            )}
          </>
        )}
      </div>

      {several && (
        <fieldset className="text-sm">
          <legend className="mb-1.5 font-medium">
            {op === "trim" || op === "blank_placeholders" ? t("columnsOptional") : t("columnsChoose")}
          </legend>
          <div className="flex max-h-44 flex-wrap gap-x-5 overflow-auto">
            {offered.map((i) => (
              <label key={i} className="flex min-h-10 items-center gap-2.5">
                <input
                  type="checkbox"
                  className="size-5 shrink-0 accent-brand-600"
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
        <label className="flex min-h-10 items-center gap-2.5 text-sm">
          <input
            type="checkbox"
            className="size-5 shrink-0 accent-brand-600"
            checked={collapse}
            onChange={(event) => setCollapse(event.target.checked)}
          />
          {t("collapse")}
        </label>
      )}
      <p className="text-sm text-muted">{t(`help.${op}`)}</p>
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
      <span title={types("null")} className="text-muted">
        {NOTHING}
      </span>
    ) : text === "" ? (
      <span className="text-muted italic">{types("blank")}</span>
    ) : (
      <Cell text={text} />
    );
  const changed = summary.columns.filter((column) => column.changed > 0);
  const become = (before: string, after: string) =>
    before === after ? before : t("becomes", { before, after });
  const nothing = summary.cells_changed + summary.rows_removed === 0;

  return (
    <>
      <Card className="flex flex-col gap-5">
        <h2 className="text-lg font-semibold">{t("impactTitle")}</h2>
        {nothing ? (
          <p>{t("nothingChanges")}</p>
        ) : (
          <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {(
              [
                ["rowsBefore", summary.rows_before],
                ["rowsAfter", summary.rows_after],
                ["rowsRemoved", summary.rows_removed],
                ["cellsChanged", summary.cells_changed],
              ] as const
            ).map(([label, value]) => (
              <div key={label}>
                <dt className="text-sm text-muted">{t(label)}</dt>
                <dd className="figure mt-0.5 text-2xl font-bold tracking-tight">{number(value)}</dd>
              </div>
            ))}
          </dl>
        )}
        {summary.warnings.map((warning) => (
          <p key={warning} className="rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-900">
            {t(`warnings.${warning as "becomes_decimal" | "formula_text"}`, {
              count: summary.formula_cells,
            })}
          </p>
        ))}
        {!nothing && (
          <Fold label={t("byStep")}>
            <ol className="flex flex-col gap-3 text-sm">
              {summary.steps.map((step, i) => (
                <li key={i} className="break-words">
                  <span className="block font-medium">{describe[i]}</span>
                  <span className="text-muted">
                    {t("stepResult", {
                      cells: number(step.cells_changed),
                      rows: number(step.rows_removed),
                    })}
                  </span>
                </li>
              ))}
            </ol>
            {changed.length > 0 && (
              <div className="-mx-6 mt-5 overflow-x-auto">
                <table className="w-full min-w-[32rem] text-left text-sm">
                  <caption className="px-6 pb-2 text-left font-semibold">{t("byColumn")}</caption>
                  <Head labels={[t("column"), t("changedCells"), t("type"), t("missing")]} />
                  <tbody>
                    {changed.map((column) => (
                      <tr key={column.index} className="border-t border-line">
                        <th scope="row" className={`${cell} font-medium`}>
                          {title(column.index)}
                        </th>
                        <td className={`${cell} figure`}>{number(column.changed)}</td>
                        <td className={cell}>
                          {become(
                            types(`types.${column.type_before}`),
                            types(`types.${column.type_after}`),
                          )}
                        </td>
                        <td className={`${cell} figure`}>
                          {become(number(column.missing_before), number(column.missing_after))}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Fold>
        )}
      </Card>

      {summary.changed_examples.length > 0 && (
        <Table title={t("examples")} note={t("examplesNote")}>
          <Head labels={[t("row"), t("column"), t("before"), t("after")]} />
          <tbody>
            {summary.changed_examples.map((example) => (
              <tr key={`${example.row}-${example.column}`} className="border-t border-line">
                <td className={`${cell} figure text-muted`}>{example.row}</td>
                <td className={cell}>{title(example.column)}</td>
                <td className={`${cell} text-muted`}>{value(example.before)}</td>
                <td className={`${cell} font-medium`}>{value(example.after)}</td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}

      {summary.removed_examples.length > 0 && (
        <Table title={t("removedExamples")} note={t("removedNote")}>
          <Head labels={[t("row"), ...summary.columns.map((column) => title(column.index))]} />
          <tbody>
            {summary.removed_examples.map((removed) => (
              <tr key={removed.row} className="border-t border-line">
                <td className={`${cell} figure text-muted`}>{removed.row}</td>
                {removed.values.map((text, i) => (
                  <td key={i} className={cell}>
                    {value(text)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </>
  );
}

function Head({ labels }: { labels: string[] }) {
  return (
    <thead className="text-muted">
      <tr>
        {labels.map((label, i) => (
          <th key={i} scope="col" className={`${cell} font-medium whitespace-nowrap`}>
            {label}
          </th>
        ))}
      </tr>
    </thead>
  );
}

function Table({ title, note, children }: { title: string; note: string; children: ReactNode }) {
  return (
    <section className="glass min-w-0 overflow-hidden rounded-card">
      <h3 className="px-4 pt-5 text-lg font-semibold sm:px-6">{title}</h3>
      <p className="px-4 text-sm text-muted sm:px-6">{note}</p>
      <div className="mt-2 overflow-x-auto pb-2">
        <table aria-label={title} className="w-full min-w-[32rem] text-left text-sm">
          {children}
        </table>
      </div>
    </section>
  );
}
